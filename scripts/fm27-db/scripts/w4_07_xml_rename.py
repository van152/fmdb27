#!/usr/bin/env python3
"""FM27 世界 XML 精准改名工具(文本级,保留原文件全部格式与顺序)。

只改动 <record> 顶层字段里匹配 (database_table_type, db_unique_id, property) 的
new_value 属性值,其余字节原样复制。嵌套在 new_value 里的同名标签不会被误改。

用法:
  # 俱乐部改名(the MongolZ -> 西北体育)
  py -V:3.12 -B w4_07_xml_rename.py --in a.xml --out b.xml \
      --club 8595303414790399722 --name 西北体育 --abbr 西北

  # 球员改名单个或多个(可重复)
  ... --person 744089131685298029=s1mple --person 2153282865168957297=niko

  # 用 JSON 计划文件(批量)
  ... --plan plan.json

JSON 计划格式:
  {"clubs": {"<uid>": {"name": "西北体育", "abbr": "西北"}},
   "people": {"<uid>": "niko"}}
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

# FM27 person/club 名称字段
P_FULL, P_SHORT, P_THIRD, P_ABBR = 1131307373, 1131638381, 1131640942, 1131164526
P_PERSON_NAME = 1348890209

FIELD_RE = re.compile(r'^(\t*)<(\w+) id="([^"]+)"(.*?)/>\s*$')
VALUE_RE = re.compile(r'value="([^"]*)"')


def xml_escape(s: str) -> str:
    return (s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
             .replace('"', '&quot;'))


def build_rules(clubs: dict, people: dict) -> dict:
    """{(tt, uid, prop): new_value}"""
    rules = {}
    for uid, spec in clubs.items():
        uid = int(uid)
        name = spec.get('name')
        abbr = spec.get('abbr')
        if name:
            for prop in (P_FULL, P_SHORT, P_THIRD):
                rules[(3, uid, prop)] = name
        if abbr:
            rules[(3, uid, P_ABBR)] = abbr
    for uid, name in people.items():
        rules[(1, int(uid), P_PERSON_NAME)] = name
    return rules


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--in', dest='src', type=Path, required=True)
    ap.add_argument('--out', dest='dst', type=Path, required=True)
    ap.add_argument('--club', nargs=3, action='append', default=[],
                    metavar=('UID', 'NAME', 'ABBR'), help='俱乐部 uid 新全名 新缩写')
    ap.add_argument('--person', action='append', default=[],
                    metavar='UID=NAME', help='球员 uid=新名字')
    ap.add_argument('--plan', type=Path, help='JSON 计划文件')
    args = ap.parse_args()

    clubs, people = {}, {}
    if args.plan:
        plan = json.loads(args.plan.read_text(encoding='utf-8'))
        clubs.update({str(k): v for k, v in plan.get('clubs', {}).items()})
        people.update({str(k): v for k, v in plan.get('people', {}).items()})
    for uid, name, abbr in args.club:
        clubs[uid] = {'name': name, 'abbr': abbr}
    for item in args.person:
        if '=' not in item:
            print(f'--person 需要 UID=NAME 形式: {item}', file=sys.stderr)
            return 2
        uid, name = item.split('=', 1)
        people[uid] = name

    if not clubs and not people:
        print('没有任何改名规则', file=sys.stderr)
        return 2

    rules = build_rules(clubs, people)

    lines = args.src.read_text(encoding='utf-8').splitlines(keepends=True)
    out: list[str] = []
    cur_tt = cur_uid = cur_prop = None
    hit = {k: 0 for k in rules}
    changed_lines = []

    for lineno, line in enumerate(lines, 1):
        m = FIELD_RE.match(line.rstrip('\n'))
        if m:
            depth, tag, fid, rest = len(m.group(1)), m.group(2), m.group(3), m.group(4)
            if depth == 3:  # 顶层字段
                if fid == 'database_table_type':
                    cur_tt = int(m.group(4).split('value="')[1].split('"')[0])
                elif fid == 'db_unique_id':
                    cur_uid = int(m.group(4).split('value="')[1].split('"')[0])
                elif fid == 'property':
                    cur_prop = int(m.group(4).split('value="')[1].split('"')[0])
                elif fid == 'new_value':
                    key = (cur_tt, cur_uid, cur_prop)
                    if key in rules:
                        old = VALUE_RE.search(rest)
                        new_val = xml_escape(rules[key])
                        if old:
                            new_line = line.replace(f'value="{old.group(1)}"',
                                                    f'value="{new_val}"', 1)
                        else:  # 没 value 属性,补上
                            new_line = line.replace(rest, f' value="{new_val}"{rest}', 1)
                        if new_line != line:
                            changed_lines.append((lineno, old.group(1) if old else '',
                                                  rules[key]))
                        line = new_line
                        hit[key] += 1
        elif line.strip() == '</record>':
            cur_tt = cur_uid = cur_prop = None
        out.append(line)

    args.dst.parent.mkdir(parents=True, exist_ok=True)
    args.dst.write_text(''.join(out), encoding='utf-8')

    print(f'写入 {args.dst} ({args.dst.stat().st_size:,} B)')
    for lineno, old, new in changed_lines:
        print(f'  L{lineno}: "{old}" -> "{new}"')
    missed = [k for k, v in hit.items() if v == 0]
    if missed:
        for k in missed:
            print(f'  [未命中] tt={k[0]} uid={k[1]} prop={k[2]}', file=sys.stderr)
        return 1
    print(f'共改 {len(changed_lines)} 处')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
