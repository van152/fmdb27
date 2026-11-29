#!/usr/bin/env python3
"""在 FM27 世界 XML(db_changes 变更日志格式)里新增自建球员。

以输入文件里现有的人员记录为模板，追加姓名、能力、生日、国籍与城市字段。
不含关系(COPY)记录、不含历史值(odvl)。国籍与城市引用必须由调用方提供。

用法:
  python -B w4_08_add_people.py --in input.xml --out output.xml --spec people.json --after-uid <uid>

people.json（ID 均为占位符，请替换为自己的 BYOG 引用）:
  [{"name":"Player A","ca":80,"pa":120,"dob":"2002-12-11",
    "nation_uid":1,"nation_dbid":1,"city_uid":1,"city_dbid":1}]

uid 规则(与 FM 编辑器一致): (dbid << 32) | 创建序号序号段
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
from pathlib import Path

T_PERSON = 1
P_NAT, P_CITY = 1349416041, 1348690537
P_NAME, P_NAME2 = 1348890209, 1348889710
P_CA, P_PA, P_DOB = 1346584898, 1347436866, 1348759394

UID_LO_START = 1  # synthetic default; override for a real input database


def reference_record(kind: str, person: dict) -> str:
    """Build a nation/city reference entirely from caller-supplied identifiers."""
    prefix = "nation" if kind == "Nnat" else kind
    try:
        uid, dbid = int(person[f"{prefix}_uid"]), int(person[f"{prefix}_dbid"])
    except KeyError as exc:
        raise ValueError(f"person spec requires {prefix}_uid and {prefix}_dbid") from exc
    return ('<record id="new_value">\n'
            '\t\t\t\t<unsigned id="id" value="1853322860" />\n'
            f'\t\t\t\t<large id="{kind}" value="{uid}" />\n'
            f'\t\t\t\t<integer id="DBID" value="{dbid}" />\n'
            '\t\t\t</record>')


def block(uid: int, prop: int, new_value: str, rand: int, dbci: int) -> str:
    return (f'\t\t<record>\n'
            f'\t\t\t<integer id="database_table_type" value="1" />\n'
            f'\t\t\t<large id="db_unique_id" value="{uid}" />\n'
            f'\t\t\t<unsigned id="property" value="{prop}" />\n'
            f'\t\t\t{new_value}\n'
            f'\t\t\t<integer id="version" value="3754" />\n'
            f'\t\t\t<integer id="db_random_id" value="{rand}" />\n'
            f'\t\t\t<integer id="DBCI" value="{dbci}" />\n'
            f'\t\t</record>\n')


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--in', dest='src', type=Path, required=True)
    ap.add_argument('--out', dest='dst', type=Path, required=True)
    ap.add_argument('--spec', type=Path, required=True, help='JSON 人员清单')
    ap.add_argument('--after-uid', type=int, required=True,
                    help='insert after the last record belonging to this input UID')
    ap.add_argument('--dry-run', action='store_true')
    args = ap.parse_args()

    people = json.loads(args.spec.read_text(encoding='utf-8'))
    lines = args.src.read_text(encoding='utf-8').splitlines(keepends=True)

    # 现有 uid / dbid / 序号,用于避免碰撞
    uid_re = re.compile(r'<large id="db_unique_id" value="(\d+)" />')
    seen_uids, seen_dbids = set(), set()
    for ln in lines:
        m = uid_re.search(ln)
        if m:
            u = int(m.group(1))
            seen_uids.add(u)
            seen_dbids.add(u >> 32)

    rng = random.Random(20261129)
    used_lo = {u & 0xFFFFFFFF for u in seen_uids}
    blocks, report = [], []
    lo = UID_LO_START
    for p in people:
        if p.get('uid'):                      # 指定 uid:补齐已存在但缺定义的人物
            uid = int(p['uid'])
            seen_uids.add(uid)
        else:
            while lo in used_lo:
                lo += 1
            while True:
                dbid = rng.randrange(100_000_000, 600_000_000)
                if dbid not in seen_dbids:
                    break
            seen_dbids.add(dbid)
            used_lo.add(lo)
            uid = (dbid << 32) | lo
        dob = p['dob'].split('-')
        rand = lambda: rng.randrange(10_000_000, 999_999_999)
        dbci = lambda: rng.randrange(1_000_000, 99_999_999)

        blocks.append(block(uid, P_NAME, f'<string id="new_value" value="{p["name"]}" />', rand(), dbci()))
        blocks.append(block(uid, P_NAME2, f'<string id="new_value" value="{p["name"]}" />', rand(), dbci()))
        blocks.append(block(uid, P_CA, f'<integer id="new_value" value="{p["ca"]}" />', rand(), dbci()))
        blocks.append(block(uid, P_PA, f'<integer id="new_value" value="{p["pa"]}" />', rand(), dbci()))
        blocks.append(block(uid, P_DOB,
                            f'<date id="new_value" day="{int(dob[2])}" month="{int(dob[1])}" year="{dob[0]}" time="0" />',
                            rand(), dbci()))
        blocks.append(block(uid, P_NAT, reference_record('Nnat', p), rand(), dbci()))
        blocks.append(block(uid, P_CITY, reference_record('city', p), rand(), dbci()))
        report.append((p['name'], uid, p['ca'], p['pa'], p['dob']))
        lo += 1

    # 定位插入点:--after-uid 最后一条记录之后
    last = -1
    for i, ln in enumerate(lines):
        m = uid_re.search(ln)
        if m and int(m.group(1)) == args.after_uid:
            last = i
    if last < 0:
        print(f'找不到 uid {args.after_uid}', file=sys.stderr)
        return 2
    end = last
    while end < len(lines) and lines[end].rstrip('\n') != '\t\t</record>':
        end += 1
    if end >= len(lines):
        print('找不到记录结尾', file=sys.stderr)
        return 2

    out = lines[:end + 1] + blocks + lines[end + 1:]
    if args.dry_run:
        print('新增:', *[f'{n} uid={u} CA={ca} PA={pa} dob={d}' for n, u, ca, pa, d in report], sep='\n  ')
        return 0

    args.dst.parent.mkdir(parents=True, exist_ok=True)
    args.dst.write_text(''.join(out), encoding='utf-8')
    print(f'写入 {args.dst} ({args.dst.stat().st_size:,} B)')
    for n, u, ca, pa, d in report:
        print(f'  + {n:10s} uid={u}  CA={ca} PA={pa} dob={d}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
