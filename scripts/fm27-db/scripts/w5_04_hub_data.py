"""W5-04 data adapters: read-only Wave 1/5 outputs -> flat hub rows."""
from __future__ import annotations

import json
import re
import sqlite3
from functools import lru_cache
from pathlib import Path

import fm27_config as cfg

OUT = cfg.SCRATCH_DIR / 'w5_04_rebuild' / 'out'
DB_PATH = OUT / 'fm27_league_warehouse.sqlite'
SRC_WH = cfg.SCRATCH_DIR / 'w2_03_warehouse' / 'out' / 'fm27_warehouse.sqlite'
W5_01 = cfg.SCRATCH_DIR / 'w5_01_league6_wire' / 'out'
EXT5 = cfg.SCRATCH_DIR / 'ext5_server_extra' / 'out'
W5_02 = cfg.SCRATCH_DIR / 'w5_02_rule_group_dict' / 'out'
W5_03 = cfg.SCRATCH_DIR / 'w5_03_league_changes' / 'out'
W1_02 = cfg.SCRATCH_DIR / 'w1_02_special' / 'out'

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


def ro() -> sqlite3.Connection:
    return sqlite3.connect(f'file:{SRC_WH}?mode=ro', uri=True)


@lru_cache(maxsize=1)
def flag_bases() -> dict[tuple[int, int], int]:
    """(table_id, row flag) -> payload offset of the first row with that flag.

    W5-01B `evidence[0].offset` is an absolute payload offset measured on the
    first row of its own flag variant; W2 wire `col_N` keys are offsets
    relative to that row start.  Subtracting the per-flag base therefore
    converts one into the other.
    """
    src_table = {25: 'comps', 3: 'clubs', 24: 'teams', 10: 'nations',
                 9: 'national_team_containers', 21: 'stadiums'}
    bases: dict[tuple[int, int], int] = {}
    conn = ro()
    try:
        for tid, table in src_table.items():
            for flag, base in conn.execute(
                    f'SELECT flag, min(wire_offset) FROM "{table}" GROUP BY flag'):
                bases[(tid, int(flag))] = int(base)
    finally:
        conn.close()
    return bases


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
            # W5-01B evidence offsets are absolute payload offsets measured on
            # the first row of the column's own flag variant; W2 wire `col_N`
            # keys are relative to that row start (which includes the flag
            # byte), so N = offset - base[flag].
            flag = int(path.split('/')[0])
            base = flag_bases().get((tid, flag))
            if base is None:
                continue
            offset = evidence[0]['offset'] - base
            # W5-01B reused the same column names for both row variants of a
            # multi-class table.  Explicit ALIASES entries name every variant
            # path individually, so only auto-generated columns need the
            # primary-class filter.
            alias = inverse.get((tid, path))
            owner = table.get('classes', [None])[0]
            if alias is None and col.get('row_class') != owner and path in primary_cols:
                continue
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


def raw_rows(tid: int):
    """Yield (uid, ordinal, dbid, {canonical_path: value}) straight from the wire.

    W2 `wire_rows.fields` uses row-0-relative `col_N` keys, which collide as soon
    as a variable-length row shifts its fields.  Re-reading the payload with the
    W1 grammar gives canonical W5-01B paths per row, which is what the named
    column map is keyed on.
    """
    import w2_01_fm27_reader as w
    import w3_03_named_export as nx
    arch = w._open('server')
    payload = arch.payload(tid)
    grammar = nx.grammar('server', tid)
    for row in w._walk(arch, tid, payload, {}, False, True):
        ops = grammar[row['flag']]
        cols = {p: v for p, _, _, _, v in
                nx.read_columns(ops, row['flag'], payload, row)}
        yield row['uid'], row['ordinal'], row['dbid'], cols


def entity_rows(table: str, tid: int, columns: list[dict],
                names: dict[str, dict[tuple[int, int], str]]):
    """Yield (uid, ordinal, dbid, name_en, name_zh_cn, *named_values)."""
    en = names['lang_en']
    zh = names['lang_zh_cn']
    for uid, ordinal, dbid, fields in raw_rows(tid):
        values = []
        for col in columns:
            val = None
            for path, _ in col['paths']:
                val = _number(fields.get(path))
                if val is not None:
                    break
            values.append(val)
        name_en = en.get((tid, uid)) or en.get((tid, dbid))
        name_zh = zh.get((tid, uid)) or zh.get((tid, dbid))
        if name_en is None and tid in (10, 24):
            # FM27 lang_db has no table_type=10 (nations) and no
            # table_type=24 (teams) rows: nation names live on 9 and team
            # names on the owning club (3) or nation (9) table.
            name_en = en.get((3, uid)) or en.get((9, uid))
            name_zh = zh.get((3, uid)) or zh.get((9, uid))
        yield (uid, ordinal, dbid, name_en, name_zh, *values)


def ext5_maps() -> tuple[dict[int, tuple], dict[int, tuple]]:
    """Return club-ordinal and NTC-ordinal EXT-5 measured extension maps.

    Cyfn is taken verbatim from the L3/L1 byte-closed decoder.  The sample
    export additionally corroborates famous identities (MU 1878 / Arsenal
    1886); where the sample has an explicit reference year for a probed
    ordinal it is preferred, otherwise the decoder value is used as decoded.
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


def rule_rows() -> tuple[list[tuple], dict]:
    data = jload(W5_02 / 'fm27_rule_group_dictionary.json')
    new_codes = set()
    for item in data.get('fm27_new_fields') or []:
        new_codes.add(item if isinstance(item, str) else item.get('code'))
    rows = []
    for f in data['fields']:
        rows.append((
            f.get('code'), f.get('name_en'), f.get('name_zh'), f.get('module'),
            f.get('value_type'), f.get('root_group_id'), f.get('source_file'),
            int(f.get('comps_frequency') or 0),
            int(f.get('basic_comps_frequency') or 0),
            1 if f.get('code') in new_codes else 0,
            f.get('enum_ref'), json.dumps(f.get('full_path') or [], ensure_ascii=False),
        ))
    return rows, data


def db_change_rows() -> tuple[list[tuple], dict]:
    data = jload(W5_03 / 'league_db_changes_dictionary.json')
    moved = set()
    migration = data.get('migration_redlines') or {}
    # `nation_migrations` maps *target* XML -> properties moved out of nation.xml
    # (nation.xml is always the source).  Only the national team container
    # target is flagged in this warehouse.
    for dst, fields in (migration.get('nation_migrations') or {}).items():
        if 'national team container' in dst.lower() and isinstance(fields, list):
            moved.update(fields)
    rows = []
    for entity, block in data['entities'].items():
        for f in block.get('fields', []):
            rows.append((
                entity, f.get('property'), f.get('property_u32'), f.get('property_s32'),
                f.get('property_be_hex'), f.get('value_type'), f.get('name_en'),
                f.get('name_zh'), int(f.get('official_dbc_count') or 0),
                1 if (f.get('property') in moved
                      and entity == 'national_team_container') else 0,
                json.dumps(f.get('enum_values') or [], ensure_ascii=False),
                json.dumps(f.get('xml_write_rule') or '', ensure_ascii=False),
            ))
    return rows, data


def hard_enum_rows() -> tuple[list[tuple], dict]:
    data = jload(W5_03 / 'hard_enums_deep_audit.json')
    rows = []
    for r in data['rows']:
        rows.append((
            r.get('code'), r.get('code_int'), r.get('deep_status'),
            r.get('baseline_verdict'), json.dumps(r.get('static_values') or [], ensure_ascii=False),
            json.dumps(r.get('static_ranges') or {}, ensure_ascii=False),
            r.get('static_evidence'), json.dumps(r.get('wave2_frida_hook') or {}, ensure_ascii=False),
        ))
    return rows, data
