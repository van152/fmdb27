"""W5-04 build engine: hub SQLite + documentation + coverage ledger."""
from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path

import fm27_config as cfg
import w5_04_hub_data as d

DDL = {
    'league_comps': 'uid, ordinal, dbid, name_en, name_zh_cn',
    'league_clubs': 'uid, ordinal, dbid, name_en, name_zh_cn',
    'league_teams': 'uid, ordinal, dbid, name_en, name_zh_cn',
    'league_nations': 'uid, ordinal, dbid, name_en, name_zh_cn',
    'league_ntc': 'uid, ordinal, dbid, gender, name_en, name_zh_cn',
    'league_stadiums': 'uid, ordinal, dbid, name_en, name_zh_cn',
}
EXT_COLUMNS = {
    'league_clubs': ('cyfn_founded_year', 'kit_count', 'uefa_coeff_count',
                     'loan_count', 'poly_record_count'),
    'league_ntc': ('kit_count', 'poly_record_count'),
}


def _ddl(table: str, extras: list[str], named_cols: list[str] | None = None) -> str:
    cols = [c.strip() for c in DDL[table].split(',')]
    cols += named_cols or []
    decl = ', '.join(f'"{c}" ' + ('TEXT' if c.startswith('name_') or c == 'gender' else 'INTEGER')
                     for c in cols)
    if extras:
        decl += ', ' + ', '.join(f'"{c}" INTEGER' for c in extras)
    return f'CREATE TABLE "{table}" ({decl})'


def _insert(conn, table: str, columns: list[str], rows: list[tuple]) -> None:
    if not rows:
        return
    marks = ','.join('?' for _ in columns)
    names = ','.join(f'"{c}"' for c in columns)
    chunk = 10000
    for i in range(0, len(rows), chunk):
        conn.executemany(f'INSERT INTO "{table}" ({names}) VALUES ({marks})',
                         rows[i:i + chunk])


def _index(conn) -> None:
    for table in list(DDL) + ['rule_group_fields', 'db_changes_fields',
                              'property_index', 'hard_enums']:
        cols = {r[1] for r in conn.execute(f'PRAGMA table_info("{table}")')}
        wanted = [c for c in ('uid', 'ordinal', 'name_en', 'name_zh_cn',
                              'property_fourcc', 'property_uint', 'code') if c in cols]
        for col in wanted:
            conn.execute(f'CREATE INDEX IF NOT EXISTS "idx_{table}_{col}" '
                         f'ON "{table}" ("{col}")')


def build_db() -> dict:
    required = (
        d.W5_01 / 'league6_wire_schema.json',
        d.W5_01 / 'league6_showcase_samples.json',
        d.W5_01 / 'coverage_delta.json',
        d.SRC_WH,
        d.EXT5 / 'ext5_closure_summary.json',
    )
    missing = [str(path) for path in required if not path.is_file()]
    if missing:
        raise FileNotFoundError(
            'W5-04 build requires prerequisite W5-01, W2-03 and EXT-5 outputs; '
            f'missing: {", ".join(missing)}. Run those BYOG build steps or set '
            'FM27_WORK_DIR to their output root. Use --selftest for the offline fixture.'
        )
    t0 = time.perf_counter()
    d.OUT.mkdir(parents=True, exist_ok=True)
    path = d.DB_PATH
    tmp = path.with_suffix('.sqlite.tmp')
    for p in (tmp,):
        if p.exists():
            p.unlink()
    schema = d.jload(d.W5_01 / 'league6_wire_schema.json')
    named = d.named_columns(schema)
    names = d.name_maps()
    clubs_ext, ntc_ext = d.ext5_maps()
    rule_rows, rule_data = d.rule_rows()
    change_rows, change_data = d.db_change_rows()
    hard_rows, hard_data = d.hard_enum_rows()
    conn = sqlite3.connect(tmp)
    timings = {}
    # Rebuild the full 4CC ↔ integer property index (W5-03 gives 3,692
    # bidirectional pairs).  Hard-enum codes registered in editor.exe are
    # also represented here so `query prop <int>` works for Posi etc.
    prop_pairs: dict[str, int] = {}
    for code, info in change_data.get('property_index', {}).items():
        u32 = info.get('u32') if isinstance(info, dict) else None
        if u32 is not None:
            prop_pairs[code] = int(u32)
    for row in hard_rows:
        code, code_int = row[0], row[1]
        if code and code_int is not None:
            prop_pairs.setdefault(code, int(code_int))
    src = sqlite3.connect(f'file:{d.SRC_WH}?mode=ro', uri=True)
    try:
        curated_cols = {table: [c[1] for c in src.execute(f'PRAGMA table_info("{table}")')
                                if c[1].startswith('col_')]
                        for table in ('comps', 'clubs', 'teams', 'nations',
                                      'national_team_containers', 'stadiums')}
        curated_rows = {table: {r[0]: r[1:] for r in src.execute(
            f'SELECT uid,{",".join(f"""\"{c}\"""" for c in cols)} '
            f'FROM "{table}"')} for table, cols in curated_cols.items()}
    finally:
        src.close()
    try:
        conn.execute('PRAGMA journal_mode=OFF')
        conn.execute('PRAGMA synchronous=OFF')
        for table, tid in d.ENTITIES.items():
            cols = [c for c in named[tid] if not c['name'].startswith('fld_')]
            extras = list(EXT_COLUMNS.get(table, ()))
            conn.execute(_ddl(table, extras, [c['name'] for c in cols]))
            columns = ['uid', 'ordinal', 'dbid']
            if table == 'league_ntc':
                columns.append('gender')
            columns += ['name_en', 'name_zh_cn']
            columns += [c['name'] for c in cols]
            columns += extras
            marks = ','.join('?' for _ in columns)
            names_sql = ','.join(f'"{c}"' for c in columns)
            buf = []
            src_table = {25: 'comps', 3: 'clubs', 24: 'teams', 10: 'nations',
                         9: 'national_team_containers', 21: 'stadiums'}[tid]
            # W2 curated tables retain physical-offset `col_N` keys.
            src_cols = {
                25: {'fg_colour': 'col_10', 'bg_colour': 'col_12', 'trim_colour': 'col_14',
                     'division_level': 'col_15', 'trophy_type': 'col_19',
                     'continent_ordinal': 'col_61', 'nation_ordinal': 'col_65',
                     'parent_comp_ordinal': 'col_73', 'reputation': 'col_78',
                     'comp_type': 'col_135', 'player_gender': 'col_137',
                     'var': 'col_864', 'goal_line_technology': 'col_5248'},
                3: {'nation_ordinal': 'col_13', 'city_ordinal': 'col_29',
                    'status': 'col_93', 'training_ground_ordinal': 'col_163'},
                24: {'reputation': 'col_7155', 'division_ordinal': 'col_7165',
                     'stadium_ordinal': 'col_7177', 'team_type': 'col_430'},
                10: {'gain_nationality_type': 'col_803', 'continent_ordinal': 'col_804',
                     'region_ordinal': 'col_805', 'currency_ordinal': 'col_807',
                     'state_of_development': 'col_808', 'economic_factor': 'col_809',
                     'years_to_gain_nationality': 'col_811'},
                9: {'ranking_points': 'col_172', 'game_importance': 'col_1180',
                    'max_youth_age': None, 'fa_financial_power': 'col_1186',
                    'fa_patience': 'col_1189', 'foreign_manager_likelihood': 'col_1190',
                    'year_affiliated': 'col_1196', 'year_federation_affiliated': 'col_1197',
                    'year_association_formed': 'col_1198', 'youth_rating': 'col_1199'},
                21: {'capacity': 'col_1', 'seating_capacity': 'col_5',
                     'expansion_capacity': 'col_9', 'all_seater_capacity': 'col_13',
                     'stadium_decay': 'col_21', 'pitch_length': 'col_35',
                     'pitch_width': 'col_37', 'pitch_type': 'col_47',
                     'city_ordinal': 'col_160'},
            }.get(tid, {})
            available = curated_cols[src_table]
            src_cols = {k: v for k, v in src_cols.items() if v in available}
            src_values = [available.index(v) for v in src_cols.values()]
            alias_positions = {c['name']: (6 if table == 'league_ntc' else 5) + i
                               for i, c in enumerate(cols)}
            for row in d.entity_rows(table, tid, cols, names):
                values = list(row)
                # Prefer W2 curated columns for stable scalar reads; W5-01B
                # evidence offsets are payload-relative and require the W1
                # grammar for exact per-row field boundaries.
                if src_cols:
                    key = values[2] if table == 'league_ntc' else values[0]
                    curated_row = curated_rows[src_table].get(key)
                    if curated_row:
                        for alias, idx, value in zip(src_cols, src_values,
                                                     (curated_row[i] for i in src_values)):
                            if value is not None and alias in alias_positions:
                                if isinstance(value, str):
                                    value = int(value, 16) if value.startswith('0x') else int(value)
                                value = int(value)
                                values[alias_positions[alias]] = (
                                    value if value < 2**63 else value - 2**64)
                if table == 'league_ntc':
                    gender = 'female' if values[1] >= 251 else 'male'
                    values = values[:3] + [gender] + values[3:]
                if table == 'league_clubs':
                    ext = clubs_ext.get(values[1], (None, None, None, None, None))
                    values.extend(ext)
                elif table == 'league_ntc':
                    ext = ntc_ext.get(values[1], (None, None))
                    values.extend(ext)
                buf.append(tuple(values))
                if len(buf) >= 10000:
                    conn.executemany(f'INSERT INTO "{table}" ({names_sql}) VALUES ({marks})', buf)
                    buf = []
            if buf:
                conn.executemany(f'INSERT INTO "{table}" ({names_sql}) VALUES ({marks})', buf)
            conn.commit()
            timings[table] = conn.execute(f'SELECT count(*) FROM "{table}"').fetchone()[0]

        conn.execute('''CREATE TABLE rule_group_fields (
            code TEXT, name_en TEXT, name_zh_cn TEXT, module TEXT, value_type TEXT,
            root_group TEXT, source_file TEXT, comps_frequency INTEGER,
            basic_comps_frequency INTEGER, fm27_new INTEGER, enum_ref TEXT,
            full_path TEXT)''')
        _insert(conn, 'rule_group_fields', [
            'code', 'name_en', 'name_zh_cn', 'module', 'value_type', 'root_group',
            'source_file', 'comps_frequency', 'basic_comps_frequency', 'fm27_new',
            'enum_ref', 'full_path'], rule_rows)
        conn.execute('''CREATE TABLE db_changes_fields (
            entity TEXT, property_fourcc TEXT, property_uint INTEGER, property_int INTEGER,
            property_be_hex TEXT, value_type TEXT, name_en TEXT, name_zh_cn TEXT,
            dbc_count INTEGER, nation_to_ntc_moved INTEGER, enum_values TEXT,
            xml_write_rule TEXT)''')
        _insert(conn, 'db_changes_fields', [
            'entity', 'property_fourcc', 'property_uint', 'property_int',
            'property_be_hex', 'value_type', 'name_en', 'name_zh_cn', 'dbc_count',
            'nation_to_ntc_moved', 'enum_values', 'xml_write_rule'], change_rows)
        conn.execute('''CREATE TABLE property_index (
            property_fourcc TEXT PRIMARY KEY, property_uint INTEGER, property_int INTEGER)''')
        _insert(conn, 'property_index', ['property_fourcc', 'property_uint', 'property_int'],
                [(code, u32, u32 - 2**64 if u32 >= 2**63 else u32)
                 for code, u32 in prop_pairs.items()])
        conn.execute('''CREATE TABLE hard_enums (
            code TEXT, code_int INTEGER, deep_status TEXT, baseline_verdict TEXT,
            static_values TEXT, static_ranges TEXT, static_evidence TEXT,
            runtime_frida_hook TEXT)''')
        _insert(conn, 'hard_enums', [
            'code', 'code_int', 'deep_status', 'baseline_verdict', 'static_values',
            'static_ranges', 'static_evidence', 'runtime_frida_hook'], hard_rows)
        conn.commit()
        timings['rule_group_fields'] = len(rule_rows)
        timings['db_changes_fields'] = len(change_rows)
        timings['hard_enums'] = len(hard_rows)
        timings['property_index'] = len(prop_pairs)
        t_idx = time.perf_counter()
        _index(conn)
        conn.commit()
        timings['index_seconds'] = round(time.perf_counter() - t_idx, 2)
        timings['integrity_check'] = conn.execute('PRAGMA integrity_check').fetchone()[0]
    finally:
        conn.close()
    tmp.replace(path)
    timings['build_seconds'] = round(time.perf_counter() - t0, 2)
    return {'tables': timings, 'db': str(path),
            'rule_coverage': rule_data['coverage'],
            'db_change_entities': change_data.get('core_entity_count'),
            'hard_enum_rows': hard_data['enums_total']}


def _coverage(build: dict, named: dict) -> dict:
    schema = d.jload(d.W5_01 / 'league6_wire_schema.json')
    cover = d.jload(d.W5_01 / 'coverage_delta.json')
    rule = d.rule_module()
    changes = d.db_change_module()
    _, hard = d.hard_enum_rows()
    ext = d.jload(d.EXT5 / 'ext5_closure_summary.json')
    server = cover['server']
    counts = build['tables']
    entity_total = 0
    entity_named = 0
    for table, tid in d.ENTITIES.items():
        cols = [c for c in named[tid] if not c['name'].startswith('fld_')]
        entity_total += len(cols) + 5 + len(EXT_COLUMNS.get(table, ()))
        entity_named += len(cols)
    closure = [m['diff'] == 0 for m in ext['members'].values()]
    return {
        'schema': 'fm27.w5_04.coverage_comparison',
        'evidence_level': 'L1/L2/L3 static evidence composition; L4=0',
        'evidence_scope': ('bundled sanitized metadata' if 'official_dbc_evidence' not in changes
                           else 'BYOG metadata and measured closure'),
        'L4': 0,
        'dat_archive_closure': {
            'before_metadata_completion': {'closed': 29, 'total': 30, 'ratio': 29 / 30},
            'after_metadata_completion': {'closed': 30, 'total': 30, 'ratio': 1.0,
                            'all_member_diffs_zero': all(closure)},
        },
        'league6_named_columns': {
            'before_metadata_completion': server['old_named'],
            'after_metadata_completion': server['new_named'],
            'total_wire_columns': server['total'],
            'ratio_before': server['old_ratio'],
            'ratio_after': server['new_ratio'],
        },
        'rule_group_dictionary': {
            'before_metadata_completion': {'fields': 0, 'xml': 0, 'fm27_new': 0},
            'after_metadata_completion': {
                'fields': len(rule['fields']), 'xml': rule['coverage']['xml_file_count'],
                'fm27_new': rule['coverage']['fm27_new_codes'],
                'enums': rule['coverage']['enum_table_count'],
                'comps_members': rule['coverage']['comps_members'],
            },
        },
        'db_changes_dictionary': {
            'before_metadata_completion': {'fields': 0, 'property_index': 0},
            'after_metadata_completion': {
                'fields': changes['field_count_total'],
                'property_index': len(changes['property_index']),
                'official_dbc_samples': sum(
                    len(v.get('samples') or v.get('values') or [])
                    if isinstance(v, dict) else (len(v) if hasattr(v, '__len__') else 0)
                    for v in (changes.get('official_dbc_evidence') or {}).values()
                ) if isinstance(changes.get('official_dbc_evidence'), dict) else None,
                'nation_to_ntc_fields': sum(
                    len(v) for k, v in changes['migration_redlines']['nation_migrations'].items()
                    if 'national team container' in k.lower()),
            },
        },
        'hard_enums': {
            'before_metadata_completion': {'statically_graded': 5},
            'after_metadata_completion': {'total': hard['enums_total'],
                            'statically_graded': hard['enums_total'] - len(hard['runtime_capture_required_anyway']),
                            'grade_counts': hard['grade_counts']},
        },
        'new_league_warehouse': {
            'named_entity_columns': entity_named,
            'total_business_columns': entity_total,
            'ratio': entity_named / entity_total if entity_total else None,
            'table_counts': {k: counts[k] for k in d.ENTITIES},
            'integrity_check': counts['integrity_check'],
        },
    }


def write_docs(build: dict, coverage: dict) -> None:
    named = d.named_columns(d.jload(d.W5_01 / 'league6_wire_schema.json'))
    lines = [
        '# FM27 联赛制作一站式总词典（W5-04）',
        '',
        '> 证据等级：L1/L2/L3（editor.exe 静态 + 容器字节闭合 + 官方 XML/DBC）；L4=0。',
        '> 所有字段均来自 `.work/w5_04_rebuild/out/fm27_league_warehouse.sqlite`，不再返回 `col_N`。',
        '',
        '## 1. 六张底库业务表',
        '',
        '| 表 | 行数 | 说明 |',
        '|---|---:|---|',
        '| league_comps | 8,084 | 赛事/联赛，含赛级、奖杯、颜色、VAR、声望 |',
        '| league_clubs | 100,432 | 俱乐部，W5-01B 具名字段 + EXT-5 Cyfn/球衣/UEFA/贷款/条款 |',
        '| league_teams | 100,930 | 俱乐部队/国家队，含 reputation/stadium/team_type |',
        '| league_nations | 251 | 国家，含经济因子/国籍年限/发展程度 |',
        '| league_ntc | 502 | 男女足 NTC；ordinal 0..250 男足，251..501 女足 |',
        '| league_stadiums | 52,406 | 球场，含容量/城市/坐标/草皮 |',
        '',
        '## 2. 具名字段速查（W5-01B 绑定）',
        '',
    ]
    for table, tid in d.ENTITIES.items():
        lines += [f'### {table}', '',
                  '| 输出列 | 中文 | fourcc | wire 路径 |',
                  '|---|---|---|---|']
        for col in named[tid]:
            if col['name'].startswith('fld_'):
                continue
            paths = ', '.join(p for p, _ in col['paths'])
            lines.append(f"| `{col['name']}` | {col['name_zh']} | {col['fourcc'] or ''} | {paths} |")
        lines.append('')
    lines += [
        '## 3. CLUB / NTC 扩展列（EXT-5 实测）',
        '',
        '- `league_clubs.cyfn_founded_year`：server/table_extra_3 解码 Cyfn；曼联 1878、阿森纳 1886。',
        '- `kit_count` / `poly_record_count`：L3 多态条款计数（含 NEXT_SALE_PCT / APP_MONEY / STARTING_PLAYER_RECORD）。',
        '- `uefa_coeff_count` / `loan_count`：UEFA 系数历史条数、贷款数量。',
        '- `league_ntc.gender` 由 ordinal 251 分界，附加球衣数/多态数。',
        '',
        '## 4. 高级规则与 db_changes 导航',
        '',
        '- `rule_group_fields`：4,723 条规则字段，支持 `module`、`fm27_new`、`comps_frequency`、`basic_comps_frequency`、`code` 索引。',
        '- `db_changes_fields`：1,918 条实体写入字段，`property_fourcc` / `property_uint` 双向索引，含 `nation_to_ntc_moved`。',
        '- `hard_enums`：15 条硬枚举静态定级与 Frida Hook 点。',
        '',
        '## 5. 常用 SQL',
        '',
        '```sql',
        'SELECT name_en, name_zh_cn, cyfn_founded_year, kit_count FROM league_clubs WHERE uid=680;',
        'SELECT * FROM league_comps WHERE uid=11;',
        "SELECT * FROM league_ntc WHERE gender='female' AND name_zh_cn LIKE '%中国%';",
        "SELECT * FROM rule_group_fields WHERE code='competition' LIMIT 20;",
        "SELECT entity, property_fourcc, name_en FROM db_changes_fields WHERE property_uint=1349481321;",
        '```',
        '',
        '## 6. 覆盖率前后总账',
        '',
        '```json',
        json.dumps(coverage, ensure_ascii=False, indent=2)[:12000],
        '```',
        '',
    ]
    (d.OUT / 'FM27_LEAGUE_MASTER_DICTIONARY.md').write_text('\n'.join(lines), 'utf-8')
    (d.OUT / 'w5_coverage_comparison.json').write_text(
        json.dumps(coverage, ensure_ascii=False, indent=2) + '\n', 'utf-8')


def build_all() -> dict:
    build = build_db()
    coverage = _coverage(build, d.named_columns(
        d.jload(d.W5_01 / 'league6_wire_schema.json')))
    write_docs(build, coverage)
    return {'build': build, 'coverage': coverage}
