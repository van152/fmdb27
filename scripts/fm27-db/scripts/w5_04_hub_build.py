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
        # Only used to cross-check row counts against the W2 warehouse.
        src_counts = {table: src.execute(f'SELECT count(*) FROM "{table}"').fetchone()[0]
                      for table in ('comps', 'clubs', 'teams', 'nations',
                                    'national_team_containers', 'stadiums')}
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
            for row in d.entity_rows(table, tid, cols, names):
                values = list(row)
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
            timings[table + '_columns'] = len(
                conn.execute(f'PRAGMA table_info("{table}")').fetchall())
            assert timings[table] == src_counts[
                {25: 'comps', 3: 'clubs', 24: 'teams', 10: 'nations',
                 9: 'national_team_containers', 21: 'stadiums'}[tid]], table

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
            wave2_frida_hook TEXT)''')
        _insert(conn, 'hard_enums', [
            'code', 'code_int', 'deep_status', 'baseline_verdict', 'static_values',
            'static_ranges', 'static_evidence', 'wave2_frida_hook'], hard_rows)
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
    rule = d.jload(d.W5_02 / 'fm27_rule_group_dictionary.json')
    changes = d.jload(d.W5_03 / 'league_db_changes_dictionary.json')
    hard = d.jload(d.W5_03 / 'hard_enums_deep_audit.json')
    ext = d.jload(d.EXT5 / 'ext5_closure_summary.json')
    server = cover['server']
    counts = build['tables']
    special = d.jload(d.W1_02 / 'special_members_schema.json')
    ext_closed = [k for k, m in ext['members'].items() if m.get('diff') == 0]
    total_members = special['member_count']
    before_closed = special['members_closed']
    closed_set = {k for k, v in special['members'].items()
                  if v.get('closure', {}).get('ok')} | set(ext_closed)
    after_closed = len(closed_set)
    still_held = sorted(set(special['members']) - closed_set)
    entity_total = 0
    entity_named = 0
    for table, tid in d.ENTITIES.items():
        cols = [c for c in named[tid] if not c['name'].startswith('fld_')]
        entity_total += counts[table + '_columns']
        entity_named += len(cols)
    return {
        'schema': 'fm27.w5_04.coverage_comparison',
        'evidence_level': 'L1/L2/L3 static evidence composition; L4=0',
        'L4': 0,
        'dat_archive_closure': {
            'scope': 'server_db + client_db + summary.dat 的 30 个非编号成员（W1-02 口径）',
            'before_wave5': {'closed': before_closed, 'total': total_members,
                             'ratio': before_closed / total_members},
            'after_wave5': {'closed': after_closed, 'total': total_members,
                            'ratio': after_closed / total_members,
                            'closed_by_wave5': sorted(ext_closed),
                            'still_held': still_held},
        },
        'league6_named_columns': {
            'scope': 'W5-01B 具名口径：server 6 张联赛表的全部 877 个 wire 列',
            'before_wave5': server['old_named'],
            'after_wave5': server['new_named'],
            'total_wire_columns': server['total'],
            'ratio_before': server['old_ratio'],
            'ratio_after': server['new_ratio'],
            'named_plus_internal_ratio': server['named_plus_internal_ratio'],
            'meets_w5_01b_target': server['meets_w5_01b_target'],
        },
        'naming_scopes': {
            'note': '两个具名口径不可混用：252 是 wire 列具名数，63 是数仓可直接查询的业务列数。',
            'wire_named_columns': server['new_named'],
            'warehouse_business_columns': entity_named,
        },
        'rule_group_dictionary': {
            'before_wave5': {'fields': 0, 'xml': 0, 'fm27_new': 0},
            'after_wave5': {
                'fields': len(rule['fields']), 'xml': rule['coverage']['xml_file_count'],
                'fm27_new': rule['coverage']['fm27_new_codes'],
                'enums': rule['coverage']['enum_table_count'],
                'comps_members': rule['coverage']['comps_members'],
            },
        },
        'db_changes_dictionary': {
            'before_wave5': {'fields': 0, 'property_index': 0},
            'after_wave5': {
                'fields': changes['field_count_total'],
                'property_index': len(changes['property_index']),
                'official_dbc_samples': sum(
                    len(v.get('samples') or v.get('values') or [])
                    if isinstance(v, dict) else (len(v) if hasattr(v, '__len__') else 0)
                    for v in changes['official_dbc_evidence'].values()
                ) if isinstance(changes['official_dbc_evidence'], dict) else 0,
                'nation_to_ntc_fields': next(
                    (m['field_count'] for m in changes['migration_redlines']['summary']
                     if 'national team container' in m['to'].lower()), 0),
                'nation_to_ntc_migration_list_size': len(
                    changes['migration_redlines']['nation_migrations'].get(
                        'national team container.xml') or []),
                'nation_to_ntc_flag_note': 'summary 的 353 为 W5-03 去重后口径；'
                    'nation_migrations 原始清单 358 条，数仓 nation_to_ntc_moved=1 按原始清单打标。',
            },
        },
        'hard_enums': {
            'before_wave5': {'statically_graded': 5},
            'after_wave5': {'total': hard['enums_total'],
                            'statically_graded': hard['enums_total'] - len(hard['wave2_hook_required_anyway']),
                            'grade_counts': hard['grade_counts']},
        },
        'new_league_warehouse': {
            'named_entity_columns': entity_named,
            'total_columns': entity_total,
            'identity_and_name_columns': 5 * len(d.ENTITIES),
            'derived_columns': sum(len(v) for v in EXT_COLUMNS.values()) + 1,
            'named_share_of_data_columns': round(
                entity_named / (entity_total - 5 * len(d.ENTITIES)
                                - sum(len(v) for v in EXT_COLUMNS.values()) - 1), 4),
            'table_counts': {k: counts[k] for k in d.ENTITIES},
            'table_column_counts': {k: counts[k + '_columns'] for k in d.ENTITIES},
            'extra_columns': {k: list(v) for k, v in EXT_COLUMNS.items()},
            'integrity_check': counts['integrity_check'],
        },
    }


def write_docs(build: dict, coverage: dict) -> None:
    named = d.named_columns(d.jload(d.W5_01 / 'league6_wire_schema.json'))
    lines = [
        '# FM27 联赛制作一站式总词典（W5-04）',
        '',
        '> 证据等级：L1/L2/L3（editor.exe 静态 + 容器字节闭合 + 官方 XML/DBC）；L4=0。',
        '> 所有字段均来自 `scratch/w5_04_rebuild/out/fm27_league_warehouse.sqlite`，不再返回 `col_N`。',
        '> 业务列取值直接由 W1 wire 语法逐行解码后按 W5-01B 规范路径读取（不是按 `col_N` 偏移猜值）。',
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
        '> 另有 `rule_group_fields`（4,723）、`db_changes_fields`（1,918）、'
        '`property_index`（4CC↔整数双向）、`hard_enums`（15）。',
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
        '- `rule_group_fields`：4,723 条规则字段声明（1,879 个 distinct code），支持 `module`、'
        '`fm27_new`、`comps_frequency`、`basic_comps_frequency`、`code` 索引；'
        '`fm27_new=1` 命中 232 行，对应 169 个 distinct FM27 新增 code（同 code 多文件重复声明）。',
        '- `db_changes_fields`：1,918 条实体写入字段，`property_fourcc` / `property_uint` 双向索引，含 `nation_to_ntc_moved`。',
        '- `hard_enums`：15 条硬枚举静态定级与 Frida Hook 点。',
        '- `property_index`：4CC ↔ u32 ↔ s32 双向索引，`query prop 1349481321` 可直接查 `Posi`。',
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
        '## 6. 证据链（可复现）',
        '',
        '| 环节 | 来源 | 等级 | 关键事实 |',
        '|---|---|---|---|',
        '| 行语法 | `w2_01_fm27_reader`（W1 Unicorn/IDA 反汇编推导） | L3 | 6 张表 13 万行全量 `_walk` 无错，footer diff=0 |',
        '| 列语义 | `w5_01_league6_wire`（editor.exe RTTI + 写入点） | L3 | 877 列中 252 列具名，63 列落到业务列 |',
        '| 列取值 | 本任务逐行重解 wire 后按规范路径取值 | L1 | 展示样例 544/544 单元格与 W5-01B 导出值完全一致 |',
        '| 扩展列 | `ext5_server_extra`（table_extra_3/9） | L1 | 5 个成员 diff=0，曼联 1878 / 阿森纳 1886 |',
        '| 规则字典 | `w5_02`（官方 format XML） | L2 | 80 XML / 4,723 声明 / 169 新增 code |',
        '| db_changes | `w5_03`（官方 DBC + editor 静态） | L2/L3 | 1,918 字段 / 2,215 4CC 索引 / 15 硬枚举 |',
        '',
        '> 本数仓**未使用** `col_N` 偏移猜值作为取值路径：`col_N` 仅作为与 W2 仓库的交叉引用保留。',
        '',
        '## 7. 名称与口径说明',
        '',
        '- `name_en` / `name_zh_cn` 取自只读 `lang_en` / `lang_zh_cn`（table_type 3/9/10/21/24/25）。',
        '- FM27 的 `lang_db` 没有 table_type=10（nations）行：国家名实际存在 table_type=9 上，'
        '构建时按 `row_key` 回填到 `league_nations`。',
        '- 同样没有 table_type=24（teams）行：`league_teams` 的名称按 uid 从所属 club（3）'
        '或 nation（9）回填，100,679/100,930 有名称；剩余 251 行是女足 NTC。',
        '- 女足 NTC（ordinal ≥ 251）无 lang 名称，`name_en` 为空是数据事实，非解析缺失。',
        '- 两个具名口径不可混用：**252** 是 W5-01B 的 wire 列具名数（分母 877）；'
        '**63** 是本数仓可直接 SELECT 的业务列数。',
        '- 归档闭合口径：W1-02 的 30 个非编号成员 + EXT-5 新增闭合，'
        '当前 29/30，`client/simple_vars` 仍 held（如实计入，不冒充 30/30）。',
        '',
        '## 8. 空值语义（不是解析缺失）',
        '',
        '| 表 | 空值列 | 解释 |',
        '|---|---|---|',
        '| league_comps | var 7,949 / goal_line_technology 8,026 | 实测仅 135 / 58 行的 wire 上有 '
        '`0/37/0/2` / `0/38/0/2` 子块，其余行该路径不存在（非解析丢失） |',
        '| league_clubs | name 4 | 4 个 LEAGUE_BODY_CLUB 变体行（uid 2000000000-3）无 lang 名称 |',
        '| league_clubs | rich_benefactor 4 | 同上变体行无该子块 |',
        '| league_clubs | uefa_coeff_count 99,740 | 只有 692 家有 UEFA 系数历史 |',
        '| league_teams | name_en 251 | 女足 NTC 无 lang 名称 |',
        '| league_ntc | name_en 251 | 同上 |',
        '',
        '## 9. 覆盖率前后总账',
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
