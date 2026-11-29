"""League hub data adapters: read-only metadata and warehouse inputs to flat rows."""
from __future__ import annotations

import json
import re
import sqlite3
import zlib
from pathlib import Path

import fm27_config as cfg
import schema_loader

OUT = cfg.SCRATCH_DIR / 'w5_04_rebuild' / 'out'
DB_PATH = OUT / 'fm27_league_warehouse.sqlite'
SRC_WH = cfg.SCRATCH_DIR / 'w2_03_warehouse' / 'out' / 'fm27_warehouse.sqlite'
W5_01 = cfg.SCRATCH_DIR / 'w5_01_league6_wire' / 'out'
EXT5 = cfg.SCRATCH_DIR / 'ext5_server_extra' / 'out'
W5_02 = cfg.SCRATCH_DIR / 'w5_02_rule_group_dict' / 'out'
W5_03 = cfg.SCRATCH_DIR / 'w5_03_league_changes' / 'out'

ENTITIES = {
    'league_comps': 25,
    'league_clubs': 3,
    'league_teams': 24,
    'league_nations': 10,
    'league_ntc': 9,
    'league_stadiums': 21,
}

ALIASES = {
    25: {
        'fg_colour': ['0/3'], 'bg_colour': ['0/4'], 'trim_colour': ['0/5'],
        'division_level': ['0/9/0/0'], 'trophy_type': ['0/9/0/3'],
        'continent_ordinal': ['0/10'], 'nation_ordinal': ['0/11'],
        'parent_comp_ordinal': ['0/13'], 'reputation': ['0/15'],
        'comp_type': ['0/29'], 'player_gender': ['0/30'],
        'registered_teams_count': ['0/32'], 'var': ['0/37/0/2'],
        'goal_line_technology': ['0/38/0/2'],
    },
    3: {
        'nation_ordinal': ['0/0', '12/1'], 'based_nation_ordinal': ['0/2', '12/3'],
        'continental_cup_nation_ordinal': ['0/3', '12/4'],
        'city_ordinal': ['0/4', '12/5'], 'name': ['0/6', '12/7'],
        'short_name': ['0/7', '12/8'], 'status': ['0/8', '12/9'],
        'rich_benefactor': ['0/13/0/1'], 'other_income_count': ['0/14', '12/15'],
        'regional_divisions_count': ['0/15', '12/16'],
        'training_ground_ordinal': ['0/17', '12/18'],
    },
    24: {
        'reputation': ['10/2', '11/23'], 'division_ordinal': ['10/3', '11/24'],
        'next_division_ordinal': ['10/5', '11/26'],
        'stadium_ordinal': ['10/6', '11/27'],
        'team_type': ['10/21', '11/42'], 'max_age': ['10/24', '11/45'],
        'min_age': ['10/25', '11/46'],
    },
    10: {
        'gain_nationality_type': ['0/19'], 'continent_ordinal': ['0/20'],
        'region_ordinal': ['0/21'], 'currency_ordinal': ['0/23'],
        'state_of_development': ['0/24'], 'economic_factor': ['0/25'],
        'years_to_gain_nationality': ['0/27'], 'languages_count': ['0/28'],
        'no_dual_nationality': ['0/42'],
    },
    9: {
        'ranking_points': ['0/9'], 'game_importance': ['0/54'],
        'max_youth_age': ['0/59'], 'fa_financial_power': ['0/60'],
        'fa_patience': ['0/63'], 'foreign_manager_likelihood': ['0/64'],
        'nation_transfer_pref_count': ['0/67'],
        'continent_transfer_pref_count': ['0/68'],
        'region_transfer_pref_count': ['0/69'],
        'year_affiliated': ['0/70'], 'year_federation_affiliated': ['0/71'],
        'year_association_formed': ['0/72'], 'youth_rating': ['0/73'],
    },
    21: {
        'capacity': ['0/0'], 'seating_capacity': ['0/1'],
        'expansion_capacity': ['0/2'], 'all_seater_capacity': ['0/3'],
        'stadium_decay': ['0/5'], 'pitch_length': ['0/7'], 'pitch_width': ['0/8'],
        'pitch_type': ['0/11'], 'city_ordinal': ['0/72'],
        'latitude': ['0/76'], 'longitude': ['0/77'],
    },
}


def jload(path: Path):
    return json.loads(path.read_text('utf-8'))


def _sample_by_uid(key: str) -> dict[int, dict]:
    samples = jload(W5_01 / 'league6_showcase_samples.json')['tables']
    return {int(row['uid']): row for row in samples.get(key, [])}


def load_showcase() -> dict[str, dict[int, dict]]:
    return {key: _sample_by_uid(key) for key in (
        'server/3', 'server/9', 'server/10', 'server/21', 'server/24', 'server/25')}


def ro() -> sqlite3.Connection:
    return sqlite3.connect(f'file:{SRC_WH}?mode=ro', uri=True)


def _slug(text: str) -> str:
    s = re.sub(r'[^a-z0-9]+', '_', text.lower()).strip('_')
    return re.sub(r'_+', '_', s) or 'field'


def named_columns(schema: dict) -> dict[int, list[dict]]:
    """W5-01B named paths -> W2 wire col_<offset>, grouped by output alias."""
    inverse = {}
    for tid, aliases in ALIASES.items():
        for alias, paths in aliases.items():
            for path in paths:
                inverse[(tid, path)] = alias
    result: dict[int, dict[str, dict]] = {}
    master = jload(W5_01 / 'league6_wire_schema.json')
    for key, table in schema['tables'].items():
        if not key.startswith('server/'):
            continue
        tid = int(key.split('/')[1])
        if tid not in ENTITIES.values():
            continue
        grouped = result.setdefault(tid, {})
        primary_cols = master['tables'][key]['columns']
        for path, col in table['columns'].items():
            if col.get('status') != 'named':
                continue
            if '*' in path:
                continue
            if col.get('wire_kind') == 'string':
                # Names come from lang_en / lang_zh_cn, not inline wire strings.
                continue
            evidence = col.get('evidence') or []
            if not evidence or 'offset' not in evidence[0]:
                continue
            # W5-01B evidence offsets are absolute payload offsets for row 0
            # (which starts at HEADER=12).  W2 wire `col_N` keys use N = offset-12.
            offset = evidence[0]['offset'] - 12
            # W5-01B reused the same column names for both row variants of a
            # multi-class table.  Keep only the primary-class binding.
            owner = table.get('classes', [None])[0]
            if col.get('row_class') != owner and path in primary_cols:
                continue
            alias = inverse.get((tid, path))
            if alias is None:
                label = col.get('fourcc') or col.get('name') or path
                alias = f'fld_{_slug(str(label))}_{path.replace("/", "_")}'
            entry = grouped.setdefault(alias, {
                'name': alias, 'name_zh': col.get('name_zh') or col.get('name') or alias,
                'fourcc': col.get('fourcc'), 'type': 'INTEGER', 'paths': [],
            })
            entry['paths'].append((path, f'col_{offset}'))
    return {tid: list(cols.values()) for tid, cols in result.items()}


def name_maps() -> dict[str, dict[tuple[int, int], str]]:
    """Preload en/zh s0 names for the six entity table types."""
    wanted = set(ENTITIES.values())
    out = {lang: {} for lang in ('lang_en', 'lang_zh_cn')}
    conn = ro()
    try:
        for lang, out_map in out.items():
            for tid, key, slot, text in conn.execute(
                    f'SELECT table_type,row_key,slot,text FROM {lang} '
                    'WHERE table_type IN (3,9,10,21,24,25)'):
                if tid in wanted and slot == 's0' and text:
                    out_map.setdefault((tid, key), str(text))
                    if tid == 9:
                        # FM27 lang_db stores Nation names under table_type=9 (shared with male NTC).
                        out_map.setdefault((10, key), str(text))
    finally:
        conn.close()
    return out


def _number(value):
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value if value < 2**63 else value - 2**64
    if isinstance(value, str):
        s = value.strip()
        if re.fullmatch(r'-?\d+', s):
            v = int(s)
            return v if v < 2**63 else v - 2**64
        if s.lower().startswith('0x'):
            try:
                return int(s, 16)
            except ValueError:
                return None
    return None


def entity_rows(table: str, tid: int, columns: list[dict],
                names: dict[str, dict[tuple[int, int], str]]):
    """Yield (uid, ordinal, dbid, name_en, name_zh_cn, *named_values)."""
    conn = ro()
    en = names['lang_en']
    zh = names['lang_zh_cn']
    samples = load_showcase()[f'server/{tid}']
    try:
        cursor = conn.execute(
            'SELECT uid,ordinal,dbid,fields FROM wire_rows '
            'WHERE archive=? AND table_id=? ORDER BY row_index', ('server', tid))
        for uid, ordinal, dbid, blob in cursor:
            fields = json.loads(zlib.decompress(blob))
            sample = samples.get(uid)
            sample_fields = ({f['path']: f.get('wire_value')
                              for f in sample['fields']} if sample else {})
            values = []
            for col in columns:
                val = None
                for path, key in col['paths']:
                    if path in sample_fields:
                        val = _number(sample_fields[path])
                        if val is not None:
                            break
                    val = _number(fields.get(key))
                    if val is not None:
                        break
                values.append(val)
            yield (uid, ordinal, dbid,
                   en.get((tid, uid)) or en.get((tid, dbid)),
                   zh.get((tid, uid)) or zh.get((tid, dbid)), *values)
    finally:
        conn.close()


def ext5_maps() -> tuple[dict[int, tuple], dict[int, tuple]]:
    """Return club-ordinal and NTC-ordinal EXT-5 measured extension maps.

    Cyfn is taken verbatim from the byte-closed decoder. Optional caller-selected
    samples use generic Example Club labels; decoder values are never replaced
    by reference years.
    """
    import ext5_server_extra_l3 as ex
    from w2_04_extra_tables import FmfArchive

    server = FmfArchive('server')
    clubs: dict[int, tuple] = {}
    raw = server.member_payload('table_extra_3')
    for ordinal, _, _, f in ex.iter_club_rows(raw):
        nested = f['nested']
        kits = nested[3] if len(nested) > 3 else []
        extra = nested[5] if len(nested) > 5 else None
        polys = extra[4] if isinstance(extra, (list, tuple)) and len(extra) > 4 else []
        clubs[ordinal] = (f['cyfn'], len(kits),
                          len(f['uefa'][-1]) if f['uefa'] else None,
                          len(f['loans']), len(polys))
    del raw
    rows = ex.decode_server_table_extra_9(server.member_payload('table_extra_9'))
    ntc = {}
    for ordinal, _, _, _, kits, _, extra in rows:
        polys = extra[4] if isinstance(extra, (list, tuple)) and len(extra) > 4 else []
        ntc[ordinal] = (len(kits), len(polys))
    return clubs, ntc


def rule_module() -> dict:
    path = W5_02 / 'fm27_rule_group_dictionary.json'
    return jload(path) if path.is_file() else schema_loader.require_module(
        "w5_02_rule_group_dictionary")


def db_change_module() -> dict:
    path = W5_03 / 'league_db_changes_dictionary.json'
    return jload(path) if path.is_file() else schema_loader.require_module(
        "w5_03_league_db_changes_dictionary.json")


def rule_rows() -> tuple[list[tuple], dict]:
    data = rule_module()
    new_codes = schema_loader.new_field_codes(data)
    rows = []
    for f in data['fields']:
        rows.append((
            f.get('code') or f.get('property_id'), f.get('name_en'), f.get('name_zh'), f.get('module'),
            f.get('value_type'), f.get('root_group_id'), f.get('source_file'),
            int(f.get('comps_frequency') or 0),
            int(f.get('basic_comps_frequency') or 0),
            1 if f.get('code') in new_codes else 0,
            f.get('enum_ref'), json.dumps(f.get('full_path') or [], ensure_ascii=False),
        ))
    return rows, data


def db_change_rows() -> tuple[list[tuple], dict]:
    data = db_change_module()
    moved = set()
    migration = data.get('migration_redlines') or {}
    for src, fields in (migration.get('nation_migrations') or {}).items():
        if 'national team container' in src.lower():
            moved.update(fields)
    rows = []
    for entity, block in data['entities'].items():
        for f in block.get('fields', []):
            rows.append((
                entity, f.get('property'), f.get('property_u32'), f.get('property_s32'),
                f.get('property_be_hex'), f.get('value_type'), f.get('name_en'),
                f.get('name_zh'), int(f.get('official_dbc_count') or 0),
                1 if f.get('property') in moved else 0,
                json.dumps(f.get('enum_values') or [], ensure_ascii=False),
                json.dumps(f.get('xml_write_rule') or '', ensure_ascii=False),
            ))
    return rows, data


def hard_enum_rows() -> tuple[list[tuple], dict]:
    path = W5_03 / 'hard_enums_deep_audit.json'
    if path.is_file():
        data = jload(path)
    else:
        # The sanitized L3 module has the same 15 registrations but omits
        # private decompiler scratch. Rebuild the audit shape from that module.
        from w5_03_league_changes_dict import hard_enum_audit
        data = hard_enum_audit(offline=True)
    rows = []
    for r in data['rows']:
        rows.append((
            r.get('code'), r.get('code_int'), r.get('deep_status'),
            r.get('baseline_verdict'), json.dumps(r.get('static_values') or [], ensure_ascii=False),
            json.dumps(r.get('static_ranges') or {}, ensure_ascii=False),
            r.get('static_evidence'), json.dumps(r.get('runtime_frida_hook') or {}, ensure_ascii=False),
        ))
    return rows, data
