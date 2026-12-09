"""给 32 支乙级战队写转会预算 2,000,000 与工资预算 200,000（周薪）。

俱乐部 uid = 球队 uid + 910593（由文件中 22 个已知配对验证，差值恒定）。
"""

from __future__ import annotations

import hashlib
import re
import shutil
import sys
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

PCTI = "1348695145"
CTBU = "1131700853"  # 'Ctbu'
CRMB = "1131572578"  # 'Crmb'
TRANSFER_BUDGET = 2_000_000
WAGE_BUDGET = 200_000
CLUB_OFFSET = 910_593
VERSION = "3569"


def collect_teams(root: ET.Element) -> dict[str, str]:
    dc = root.find('./list[@id="db_changes"]')
    teams = {}
    for x in dc:
        q = x.find('./unsigned[@id="property"]')
        if q is None or q.get('value') != PCTI:
            continue
        nv = x.find('./record[@id="new_value"]')
        if nv is None:
            continue
        d = nv.find('./integer[@id="DBID"]')
        t = nv.find('./large[@id="Ttea"]')
        if d is not None and t is not None and 2001250001 <= int(d.get('value')) <= 2001250032:
            teams[d.get('value')] = t.get('value')
    return teams


def verify_club_offset(root: ET.Element, teams: dict[str, str]) -> int:
    dc = root.find('./list[@id="db_changes"]')
    club_uids = set()
    for x in dc:
        t = x.find('./integer[@id="database_table_type"]')
        u = x.find('./large[@id="db_unique_id"]')
        if t is not None and t.get('value') == '3' and u is not None and u.get('value').startswith('85953033'):
            club_uids.add(int(u.get('value')))
    diffs = {cu - int(tu) for tu in teams.values() for cu in club_uids if abs(cu - int(tu)) < 10_000_000}
    print(f"已知俱乐部配对差值: {sorted(diffs)}")
    if diffs != {CLUB_OFFSET}:
        raise RuntimeError(f"俱乐部偏移不一致: {diffs}")
    return len(diffs)


def render(club_uid: int, prop: str, value: int) -> str:
    seed = f"{club_uid}:{prop}".encode()
    rand = int.from_bytes(hashlib.md5(seed).digest()[:4], 'big') % 2_000_000_000 + 1
    return (
        "\t\t<record>\n"
        '\t\t\t<integer id="database_table_type" value="3"/>\n'
        f'\t\t\t<large id="db_unique_id" value="{club_uid}"/>\n'
        f'\t\t\t<unsigned id="property" value="{prop}"/>\n'
        f'\t\t\t<integer id="new_value" value="{value}"/>\n'
        f'\t\t\t<integer id="version" value="{VERSION}"/>\n'
        f'\t\t\t<integer id="db_random_id" value="{rand}"/>\n'
        "\t\t</record>\n"
    )


def process(xml_path: Path, apply: bool) -> int:
    root = ET.parse(xml_path).getroot()
    teams = collect_teams(root)
    if len(teams) != 32:
        print(f"ERROR 找到 {len(teams)} 支球队，应为 32", file=sys.stderr)
        return 1
    verify_club_offset(root, teams)

    raw = xml_path.read_text(encoding="utf-8")
    marker = "\n\t</list>\n</record>"
    idx = raw.rfind(marker)
    if idx < 0:
        print("ERROR 找不到 db_changes 结束标签", file=sys.stderr)
        return 1

    block = []
    for dbid in sorted(teams, key=int):
        club_uid = int(teams[dbid]) + CLUB_OFFSET
        block.append(render(club_uid, CTBU, TRANSFER_BUDGET))
        block.append(render(club_uid, CRMB, WAGE_BUDGET))

    print(f"写入 {len(teams)} 队 × 2 字段 = {len(block)} 条记录")
    print(f"转会预算 {TRANSFER_BUDGET:,} / 工资预算 {WAGE_BUDGET:,}（周薪）")
    if not apply:
        print("DRY-RUN：未写入。")
        return 0

    new_raw = raw[:idx + 1] + "".join(block) + raw[idx + 1:]
    check = ET.fromstring(new_raw)

    dc = check.find('./list[@id="db_changes"]')
    for prop, want in ((CTBU, TRANSFER_BUDGET), (CRMB, WAGE_BUDGET)):
        got = [x for x in dc if (q := x.find('./unsigned[@id="property"]')) is not None and q.get('value') == prop]
        vals = {x.find('./integer[@id="new_value"]').get('value') for x in got}
        uids = {x.find('./large[@id="db_unique_id"]').get('value') for x in got}
        print(f"{prop}: {len(got)} 条, 值={vals}, 唯一俱乐部={len(uids)}")
        if len(got) != 32 or vals != {str(want)} or len(uids) != 32:
            print(f"ERROR {prop} 校验失败", file=sys.stderr)
            return 1

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup = xml_path.with_name(f"{xml_path.name}.bak_budget_{stamp}")
    shutil.copy2(xml_path, backup)
    with xml_path.open("w", encoding="utf-8", newline="") as f:
        f.write(new_raw)
    print(f"备份: {backup}")
    print(f"写入: {xml_path}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: python apply_club_budget.py <xml> [--apply]", file=sys.stderr)
        raise SystemExit(2)
    target = Path(sys.argv[1])
    if not target.exists():
        print(f"找不到文件: {target}", file=sys.stderr)
        raise SystemExit(2)
    raise SystemExit(process(target, "--apply" in sys.argv))
