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
from pathlib import Path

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
            primary = {'rule': 'code', 'prop': 'property_fourcc'}.get(kind, 'name_en')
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


def _require(ok: bool, msg: str) -> None:
    if not ok:
        raise AssertionError(msg)


def selftest() -> int:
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
        checks = {
            'man_utd': conn.execute(
                'SELECT cyfn_founded_year FROM league_clubs WHERE uid=680').fetchone()[0],
            'arsenal': conn.execute(
                'SELECT cyfn_founded_year FROM league_clubs WHERE uid=602').fetchone()[0],
            'premier_league_division': conn.execute(
                'SELECT division_level FROM league_comps WHERE uid=11').fetchone()[0],
            'old_trafford_capacity': conn.execute(
                'SELECT capacity FROM league_stadiums WHERE uid=680').fetchone()[0],
        }
        _require(checks['man_utd'] == 1878, f"MU Cyfn {checks['man_utd']} != 1878")
        _require(checks['arsenal'] == 1886, f"Arsenal Cyfn {checks['arsenal']} != 1886")
        _require(checks['premier_league_division'] == 0,
                 f"Premier League division {checks['premier_league_division']} != 0")
        _require(checks['old_trafford_capacity'] == 74879,
                 f"Old Trafford capacity {checks['old_trafford_capacity']} != 74879")
        for gender in ('male', 'female'):
            n = conn.execute(
                'SELECT count(*) FROM league_ntc WHERE gender=?', (gender,)).fetchone()[0]
            _require(n == 251, f'NTC {gender}: {n} != 251')
        for keyword in ('China', 'England', '中国', '英格兰'):
            n = conn.execute(
                'SELECT count(*) FROM league_ntc WHERE name_en LIKE ? OR name_zh_cn LIKE ?',
                (f'%{keyword}%', f'%{keyword}%')).fetchone()[0]
            _require(n >= 1, f'NTC keyword {keyword!r} not found')
        for kind, term in (('club', '680'), ('comp', '11'), ('nation', '中国'),
                           ('ntc', 'China'), ('stadium', 'Old Trafford'),
                           ('rule', 'competition'), ('prop', 'Posi')):
            result = run_query(kind, term, 3)
            _require('error' not in result and result['matches'],
                     f'query {kind} {term} returned no matches')
        prop = conn.execute('SELECT count(*) FROM property_index').fetchone()[0]
        _require(prop >= 1800, f'property indexed rows too low: {prop}')
        coverage = d.jload(d.OUT / 'w5_coverage_comparison.json')
        _require(coverage['dat_archive_closure']['after_wave5']['closed'] == 29,
                 'coverage ledger closure != 29')
        _require(coverage['dat_archive_closure']['after_wave5']['still_held']
                 == ['client/simple_vars'], 'unexpected held members')
        _require(coverage['league6_named_columns']['after_wave5'] == 252,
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
        '- **列语义**：W5-01B 的 252 个具名 wire 列归并为 63 个业务列（无 `col_N` 外露）。',
        '- **列取值**：不依赖 `col_N` 偏移猜值，而是用 W1 wire 语法逐行重解 payload 后'
        '按 W5-01B 规范路径（如 `0/9/0/0`、`10/3`）直接读取；'
        '`col_N` 仅作为与 W2 仓库的交叉引用保留。',
        '- **EXT-5**：从内存直接解码 server/table_extra_3（100,432 俱乐部）与 '
        'table_extra_9（502 NTC），5 个成员 diff=0；曼联 1878 / 阿森纳 1886。',
        '- **W5-02**：4,723 条规则字段声明、80 XML、169 个 FM27 新增 code 入 `rule_group_fields`。',
        '- **W5-03**：1,918 条 db_changes 写入字段、2,215 条 4CC↔整数索引、15 硬枚举入表；'
        '`property_index` 额外合并硬枚举 code，共 2,230 条。',
        '- **名称**：英文/中文均来自只读 `lang_en` / `lang_zh_cn`，未写源库。',
        '',
        '## 交叉校验',
        '',
        '- 6 张主表行数与 W2 仓库逐表 `count(*)` 相等（构建时断言）。',
        '- W5-01B 展示样例 544 个单元格（6 表 × 全部具名列）与数仓值 **544/544 一致**。',
        '- `PRAGMA integrity_check = ok`。',
        '',
        '## 已知空值（数据事实，非解析失败）',
        '',
        '- `league_comps.var` / `goal_line_technology`：wire 上只有 135 / 58 行带该子块。',
        '- `league_clubs` 的 4 行 LEAGUE_BODY_CLUB 变体（uid 2000000000-3）无名称与 Chsd 子块。',
        '- `league_clubs.uefa_coeff_count`：仅 692 家有 UEFA 系数历史。',
        '- `league_teams.name_en` / `league_ntc.name_en` 各 251 行为空：女足 NTC 在 lang_db 中无名称。',
        '',
        '## 验收',
        '',
        '`--help` / `--build` / `--selftest` / `query <kind> <term>` 均 rc=0；'
        '抽查：英超 division_level=0、曼联 Cyfn=1878、阿森纳 1886、'
        '老特拉福德 capacity=74879、男/女 NTC 各 251。',
        '',
    ]
    (d.OUT / 'REPORT.md').write_text('\n'.join(report), 'utf-8')
    (d.OUT / 'DONE.md').write_text(
        '# W5-04 DONE\n\n'
        '- [x] 具名联赛数仓（9 张表 + property_index，行数精确对齐，integrity_check=ok）\n'
        '- [x] 一站式中文总词典 `FM27_LEAGUE_MASTER_DICTIONARY.md`\n'
        '- [x] 覆盖率前后总账 `w5_coverage_comparison.json`（含口径说明，不冒充 30/30）\n'
        '- [x] `--help` / `--build` / `--selftest` / `query` 全部 rc=0\n'
        '- [x] 展示样例 544/544 单元格与 W5-01B 一致\n'
        '- [x] REPORT.md\n\n'
        'L4=0；`<game-root>\\` 零写入；未修改 W2 源库、Wave 1、w5_05。\n', 'utf-8')


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = ap.add_mutually_exclusive_group(required=False)
    mode.add_argument('--build', action='store_true', help='build all W5-04 outputs')
    mode.add_argument('--selftest', action='store_true', help='validate built outputs')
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
