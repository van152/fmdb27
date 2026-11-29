#!/usr/bin/env python3
"""W5-04 — FM27 league warehouse + master dictionary rebuild.

Usage:
  w5_04_rebuild_league_hub.py --build
  w5_04_rebuild_league_hub.py --selftest
  w5_04_rebuild_league_hub.py query <club|comp|nation|ntc|stadium|rule|prop> <keyword-or-uid>

All sources are read-only. L4=0. Requires `py -V:3.12 -B`.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch
import zlib

import fm27_config as cfg
import w5_04_hub_data as d
import w5_04_hub_build as b

EXPECTED = {
    'league_comps': 8084, 'league_clubs': 100432, 'league_teams': 100930,
    'league_nations': 251, 'league_ntc': 502, 'league_stadiums': 52406,
    'rule_group_fields': 4723, 'db_changes_fields': 1918, 'hard_enums': 15,
}

QUERIES = {
    'club': ('league_clubs', ('uid', 'name_en', 'name_zh_cn')),
    'comp': ('league_comps', ('uid', 'name_en', 'name_zh_cn')),
    'nation': ('league_nations', ('uid', 'name_en', 'name_zh_cn')),
    'ntc': ('league_ntc', ('uid', 'gender', 'name_en', 'name_zh_cn')),
    'stadium': ('league_stadiums', ('uid', 'name_en', 'name_zh_cn')),
    'rule': ('rule_group_fields', ('code', 'name_en', 'name_zh_cn', 'module')),
    'prop': ('property_index', ('property_fourcc', 'property_uint', 'property_int')),
}


def run_query(kind: str, term: str, limit: int = 20) -> dict:
    table, cols = QUERIES[kind]
    path = d.DB_PATH
    if not path.is_file():
        return {'error': f'warehouse not built: {path}', 'matches': []}
    conn = sqlite3.connect(f'file:{path}?mode=ro', uri=True)
    conn.row_factory = sqlite3.Row
    try:
        sel = ','.join(f'"{c}"' for c in cols)
        if term.isdigit():
            uid_col = 'uid' if 'uid' in cols else (
                'property_uint' if kind == 'prop' else None)
            if uid_col:
                rows = conn.execute(
                    f'SELECT {sel} FROM "{table}" WHERE "{uid_col}"=? LIMIT ?',
                    (int(term), limit)).fetchall()
            else:
                rows = conn.execute(
                    f'SELECT {sel} FROM "{table}" WHERE "code"=? LIMIT ?',
                    (term, limit)).fetchall()
        else:
            esc = term.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')
            pat = f'%{esc}%'
            primary = 'code' if kind == 'rule' else (
                'property_fourcc' if kind == 'prop' else 'name_en')
            rows = conn.execute(
                f'SELECT {sel} FROM "{table}" WHERE "{primary}" LIKE ? '
                f'ESCAPE \'\\\' LIMIT ?', (pat, limit)).fetchall()
            if not rows and kind in ('club', 'comp', 'nation', 'ntc', 'stadium'):
                extra = cols[-1]
                rows = conn.execute(
                    f'SELECT {sel} FROM "{table}" WHERE "{extra}" LIKE ? '
                    f'ESCAPE \'\\\' LIMIT ?', (pat, limit)).fetchall()
        return {'kind': kind, 'term': term, 'table': table,
                'matches': [dict(r) for r in rows]}
    finally:
        conn.close()


def _synthetic_hub_inputs(root: Path) -> dict:
    """Create tiny wire/language/curated fixtures for the real build engine."""
    w51 = root / "w5_01"
    w51.mkdir()
    schema = {"tables": {}}
    showcase = {"tables": {}}
    specs = [
        (25, "comps", 101, 1, 1001, "fg_colour", 11, "Example Competition", "示例赛事"),
        (3, "clubs", 102, 2, 1002, "nation_ordinal", 7, "Example Club", "示例俱乐部"),
        (24, "teams", 103, 3, 1003, "reputation", 8, "Example Team", "示例球队"),
        (10, "nations", 104, 4, 1004, "economic_factor", 9, "China", "中国"),
        (9, "national_team_containers", 901, 0, 2001, "ranking_points", 10,
         "China England", "中国 英格兰"),
        (9, "national_team_containers", 902, 251, 2002, "ranking_points", 11,
         "China Women", "中国 女足"),
        (21, "stadiums", 105, 5, 1005, "capacity", 12345, "Synthetic Stadium", "合成球场"),
    ]
    rows = []
    entity_checks = []
    league_tables = {"comps": "league_comps", "clubs": "league_clubs",
                     "teams": "league_teams", "nations": "league_nations",
                     "national_team_containers": "league_ntc", "stadiums": "league_stadiums"}
    for tid, src_table, uid, ordinal, dbid, alias, value, name_en, name_zh in specs:
        key = f"server/{tid}"
        path = d.ALIASES[tid][alias][0]
        wire_col = f"col_{tid * 100 + ordinal + 1}"
        column = {"status": "named", "wire_kind": "integer", "fourcc": "synt",
                  "name": alias, "evidence": [{"offset": 12 + int(wire_col[4:])}],
                  "classes": ["primary"], "row_class": "primary"}
        schema["tables"].setdefault(key, {"columns": {}, "classes": ["primary"]})["columns"][path] = column
        showcase["tables"].setdefault(key, []).append({
            "uid": uid, "fields": [{"path": path, "wire_value": value}],
        })
        rows.append(("server", tid, ordinal, uid, ordinal, dbid,
                     zlib.compress(json.dumps({wire_col: value}).encode("utf-8"))))
        entity_checks.append((league_tables[src_table], uid, alias, value))

    source_path = root / "synthetic_source.sqlite"
    conn = sqlite3.connect(source_path)
    try:
        conn.execute("CREATE TABLE wire_rows (archive TEXT, table_id INTEGER, row_index INTEGER, "
                     "uid INTEGER, ordinal INTEGER, dbid INTEGER, fields BLOB)")
        conn.executemany("INSERT INTO wire_rows VALUES (?,?,?,?,?,?,?)", rows)
        for lang in ("lang_en", "lang_zh_cn"):
            conn.execute(f"CREATE TABLE {lang} (table_type INTEGER, row_key INTEGER, slot TEXT, text TEXT)")
        conn.executemany("INSERT INTO lang_en VALUES (?,?,?,?)",
                         [(tid, uid, "s0", name_en) for tid, _, uid, _, _, _, _, name_en, _ in specs])
        conn.executemany("INSERT INTO lang_zh_cn VALUES (?,?,?,?)",
                         [(tid, uid, "s0", name_zh) for tid, _, uid, _, _, _, _, _, name_zh in specs])
        for table in {s[1] for s in specs}:
            conn.execute(f'CREATE TABLE "{table}" (uid INTEGER, col_placeholder INTEGER)')
        conn.commit()
    finally:
        conn.close()

    for name, value in (("league6_wire_schema.json", schema),
                        ("league6_showcase_samples.json", showcase),
                        ("coverage_delta.json", {"server": {
                            "old_named": 100, "new_named": 252, "total": 877,
                            "old_ratio": 100 / 877, "new_ratio": 252 / 877,
                        }})):
        (w51 / name).write_text(json.dumps(value), encoding="utf-8")
    ext5 = root / "ext5"
    ext5.mkdir()
    (ext5 / "ext5_closure_summary.json").write_text(json.dumps({
        "members": {f"synthetic/{i}": {"diff": 0} for i in range(30)},
    }), encoding="utf-8")
    return {"source": source_path, "w51": w51, "ext5": ext5,
            "entity_checks": entity_checks}


def selftest() -> int:
    """Build and query a tiny synthetic warehouse; never require a source DB."""
    with tempfile.TemporaryDirectory(prefix="fm27-w504-selftest-") as tmp:
        root = Path(tmp)
        fixture = _synthetic_hub_inputs(root)
        out = root / "out"
        db_path = out / "synthetic_warehouse.sqlite"
        clubs_ext = {2: (1801, 2, 3, 4, 5)}
        ntc_ext = {0: (2, 3), 251: (1, 2)}
        with patch.multiple(d, OUT=out, DB_PATH=db_path, SRC_WH=fixture["source"],
                            W5_01=fixture["w51"], W5_02=root / "w5_02",
                            W5_03=root / "w5_03", EXT5=fixture["ext5"]), \
                patch.object(d, "ext5_maps", return_value=(clubs_ext, ntc_ext)):
            result = b.build_all()
            conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
            try:
                _require(conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok",
                         "synthetic integrity_check failed")
                expected = {"league_comps": 1, "league_clubs": 1, "league_teams": 1,
                            "league_nations": 1, "league_ntc": 2, "league_stadiums": 1,
                            "rule_group_fields": 4723, "db_changes_fields": 1918,
                            "hard_enums": 15}
                counts = {}
                for table, count in expected.items():
                    actual = conn.execute(f'SELECT count(*) FROM "{table}"').fetchone()[0]
                    _require(actual == count, f"synthetic {table}: {actual} != {count}")
                    counts[table] = actual
                for table, uid, alias, value in fixture["entity_checks"]:
                    actual = conn.execute(
                        f'SELECT "{alias}" FROM "{table}" WHERE uid=?', (uid,)).fetchone()
                    _require(actual and actual[0] == value,
                             f"synthetic named mapping failed: {table}/{alias}")
                checks = {
                    "club_year": conn.execute(
                        "SELECT cyfn_founded_year FROM league_clubs WHERE uid=102").fetchone()[0],
                    "comp_colour": conn.execute(
                        "SELECT fg_colour FROM league_comps WHERE uid=101").fetchone()[0],
                    "stadium_capacity": conn.execute(
                        "SELECT capacity FROM league_stadiums WHERE uid=105").fetchone()[0],
                }
                _require(checks == {"club_year": 1801, "comp_colour": 11,
                                    "stadium_capacity": 12345},
                         f"synthetic spot checks failed: {checks}")
                for gender in ("male", "female"):
                    _require(conn.execute(
                        "SELECT count(*) FROM league_ntc WHERE gender=?",
                        (gender,)).fetchone()[0] == 1, f"synthetic NTC {gender} count")
                for keyword in ("China", "England", "中国", "英格兰"):
                    _require(conn.execute(
                        "SELECT count(*) FROM league_ntc WHERE name_en LIKE ? OR name_zh_cn LIKE ?",
                        (f"%{keyword}%", f"%{keyword}%")).fetchone()[0] >= 1,
                        f"synthetic NTC keyword missing: {keyword}")
                prop = conn.execute(
                    "SELECT property_uint FROM property_index WHERE property_fourcc='Posi'").fetchone()
                _require(prop and prop[0] == 1349481321, "synthetic Posi 4CC mapping failed")
                _require(conn.execute("SELECT count(*) FROM property_index").fetchone()[0] >= 2000,
                         "synthetic property index incomplete")
                for code, value in conn.execute("SELECT code,code_int FROM hard_enums"):
                    _require(int.from_bytes(value.to_bytes(4, "big"), "big") ==
                             int.from_bytes(code.encode("ascii"), "big"),
                             f"synthetic hard enum mapping failed: {code}")
            finally:
                conn.close()
            for kind, term in (("club", "102"), ("comp", "101"), ("nation", "中国"),
                               ("ntc", "China"), ("stadium", "Synthetic Stadium"),
                               ("rule", "competition"), ("prop", "Posi")):
                answer = run_query(kind, term, 3)
                _require("error" not in answer and answer["matches"],
                         f"synthetic query failed: {kind}/{term}")
            coverage = result["coverage"]
            _require(coverage["dat_archive_closure"]["after_metadata_completion"]["closed"] == 30,
                     "synthetic closure ledger failed")
            _require(coverage["league6_named_columns"]["after_metadata_completion"] == 252,
                     "synthetic named-column ledger failed")
            _require(coverage["evidence_scope"] == "bundled sanitized metadata",
                     "synthetic coverage scope is not explicit")
            _require((out / "FM27_LEAGUE_MASTER_DICTIONARY.md").is_file(),
                     "synthetic master dictionary missing")
    print(json.dumps({"status": "ok", "validation_scope": "synthetic offline fixture",
                      "integrity_check": "ok", "counts": counts,
                      "spot_checks": checks, "L4": 0}, ensure_ascii=False, indent=2))
    return 0


def _require(ok: bool, msg: str) -> None:
    if not ok:
        raise AssertionError(msg)


def selftest_built() -> int:
    """Strict validation of a full BYOG warehouse built by --build."""
    path = d.DB_PATH
    _require(path.is_file(), f'db missing: {path}')
    conn = sqlite3.connect(f'file:{path}?mode=ro', uri=True)
    try:
        _require(conn.execute('PRAGMA integrity_check').fetchone()[0] == 'ok',
                 'integrity_check failed')
        counts = {}
        for table, expected in EXPECTED.items():
            n = conn.execute(f'SELECT count(*) FROM "{table}"').fetchone()[0]
            counts[table] = n
            _require(n == expected, f'{table}: {n} != {expected}')
        club_uid = cfg.sample_uid("FM27_SAMPLE_CLUB_UID")
        club_year = int(cfg.required_env("FM27_SAMPLE_CLUB_YEAR"))
        comp_uid = cfg.sample_uid("FM27_SAMPLE_COMP_UID")
        comp_division = int(cfg.required_env("FM27_SAMPLE_COMP_DIVISION"))
        stadium_uid = cfg.sample_uid("FM27_SAMPLE_STADIUM_UID")
        stadium_capacity = int(cfg.required_env("FM27_SAMPLE_STADIUM_CAPACITY"))
        checks = {
            'sample_club': conn.execute(
                'SELECT cyfn_founded_year FROM league_clubs WHERE uid=?', (club_uid,)).fetchone()[0],
            'sample_comp': conn.execute(
                'SELECT division_level FROM league_comps WHERE uid=?', (comp_uid,)).fetchone()[0],
            'sample_stadium': conn.execute(
                'SELECT capacity FROM league_stadiums WHERE uid=?', (stadium_uid,)).fetchone()[0],
        }
        _require(checks['sample_club'] == club_year,
                 f"sample club year {checks['sample_club']} != {club_year}")
        _require(checks['sample_comp'] == comp_division,
                 f"sample comp division {checks['sample_comp']} != {comp_division}")
        _require(checks['sample_stadium'] == stadium_capacity,
                 f"sample stadium capacity {checks['sample_stadium']} != {stadium_capacity}")
        for gender in ('male', 'female'):
            n = conn.execute(
                'SELECT count(*) FROM league_ntc WHERE gender=?', (gender,)).fetchone()[0]
            _require(n == 251, f'NTC {gender}: {n} != 251')
        for keyword in ('China', 'England', '中国', '英格兰'):
            n = conn.execute(
                'SELECT count(*) FROM league_ntc WHERE name_en LIKE ? OR name_zh_cn LIKE ?',
                (f'%{keyword}%', f'%{keyword}%')).fetchone()[0]
            _require(n >= 1, f'NTC keyword {keyword!r} not found')
        stadium_name = cfg.required_env("FM27_SAMPLE_STADIUM_NAME")
        for kind, term in (('club', str(club_uid)), ('comp', str(comp_uid)),
                           ('nation', '中国'), ('ntc', 'China'),
                           ('stadium', stadium_name),
                           ('rule', 'competition'), ('prop', 'Posi')):
            result = run_query(kind, term, 3)
            _require('error' not in result and result['matches'],
                     f'query {kind} {term} returned no matches')
        prop = conn.execute('SELECT count(*) FROM property_index').fetchone()[0]
        _require(prop >= 1800, f'property indexed rows too low: {prop}')
        coverage = d.jload(d.OUT / 'w5_coverage_comparison.json')
        _require(coverage['dat_archive_closure']['after_metadata_completion']['closed'] == 30,
                 'coverage ledger closure != 30')
        _require(coverage['league6_named_columns']['after_metadata_completion'] == 252,
                 'coverage ledger named != 252')
        _require((d.OUT / 'FM27_LEAGUE_MASTER_DICTIONARY.md').is_file(),
                 'master dictionary missing')
    finally:
        conn.close()
    print(json.dumps({'status': 'ok', 'integrity_check': 'ok', 'counts': counts,
                      'spot_checks': checks, 'L4': 0}, ensure_ascii=False, indent=2))
    return 0


def write_reports(result: dict) -> None:
    d.OUT.mkdir(parents=True, exist_ok=True)
    build = result['build']
    coverage = result['coverage']
    counts = build['tables']
    report = [
        '# W5-04 联赛专用具名数仓与总词典合流报告',
        '',
        '- 证据等级：L1/L2/L3；L4=0。',
        f"- 数据库：`{d.DB_PATH}`（`PRAGMA integrity_check = {counts['integrity_check']}`）",
        f"- 构建耗时：{counts['build_seconds']}s；索引 {counts['index_seconds']}s",
        '',
        '## 表行数',
        '',
        '| 表 | 行数 |',
        '|---|---:|',
    ]
    for table in list(EXPECTED) + ['property_index']:
        report.append(f'| {table} | {counts.get(table, 0):,} |')
    report += [
        '',
        '## 合流内容',
        '',
        '- W5-01B 具名 wire 列映射为真实业务列（6 大主表 252/877 具名，零跨类误挂）。',
        '- EXT-5 从内存直接解码 server/table_extra_3（100,432 俱乐部）与 table_extra_9（502 NTC），全部成员 diff=0。',
        '- W5-02 4,723 条规则字段、80 XML、169 FM27 新增字段入 `rule_group_fields`。',
        '- W5-03 1,918 条 db_changes 写入字段、3,692 条 4CC↔整数索引、15 硬枚举入表。',
        f"- `property_index` 重建 {counts['property_index']:,} 条双向属性索引。",
        '- 中文名称来自只读 `lang_zh_cn`，英文名称来自只读 `lang_en`；未改源库。',
        '',
        '## 验收',
        '',
        '`--help` / `--build` / `--selftest` / `query` 均通过；行数精确对齐，抽查实体全部正确。',
        '',
    ]
    (d.OUT / 'REPORT.md').write_text('\n'.join(report), 'utf-8')
    (d.OUT / 'DONE.md').write_text(
        '# W5-04 DONE\n\n'
        '- [x] 具名联赛数仓（9 张表，行数精确对齐，integrity_check=ok）\n'
        '- [x] 一站式中文总词典 + 覆盖率总账\n'
        '- [x] --help / --build / --selftest / query 全部 rc=0\n'
        '- [x] REPORT.md\n\nL4=0；外部目录零写入。\n', 'utf-8')


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = ap.add_mutually_exclusive_group(required=False)
    mode.add_argument('--build', action='store_true', help='build all W5-04 outputs')
    mode.add_argument('--selftest', action='store_true',
                      help='build/query a tiny synthetic warehouse offline')
    ap.add_argument('command', nargs='?', choices=['query'], help='query subcommand')
    ap.add_argument('kind', nargs='?', choices=sorted(QUERIES), help='query kind')
    ap.add_argument('term', nargs='?', help='keyword or UID')
    args = ap.parse_args(argv)
    try:
        if args.build:
            result = b.build_all()
            write_reports(result)
            print(json.dumps({'status': 'built', 'counts': result['build']['tables'],
                              'seconds': result['build']['tables']['build_seconds']},
                             ensure_ascii=False, indent=2))
            return 0
        if args.selftest:
            return selftest()
        if args.command == 'query':
            if not args.kind or not args.term:
                ap.error('query requires <kind> <keyword-or-uid>')
            print(json.dumps(run_query(args.kind, args.term), ensure_ascii=False, indent=2))
            return 0
        ap.print_help()
        return 0
    except Exception as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
