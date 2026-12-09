"""给 32 支乙级战队加一笔政府债务。

本金 1,894,261；利率 1%；2026-07-01 至 2036-06-30（10 年）。
来源 sour=5 (State/政府)。同时打开 Chdb 债务开关。
"""

from __future__ import annotations

import hashlib
import shutil
import sys
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

PCTI = "1348695145"
CDBT = "1130652276"  # 'Cdbt'
CHDB = "1130914914"  # 'Chdb'
CLUB_OFFSET = 910_593
VERSION = "3569"

PRINCIPAL = 1_894_261
SOURCE = 5  # State / 政府
START = (1, 7, 2026)
END = (30, 6, 2036)
RATE = "1.000000"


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


def render(club_uid: int, prop: str, body: str) -> str:
    seed = f"{club_uid}:{prop}:debt".encode()
    rand = int.from_bytes(hashlib.md5(seed).digest()[:4], 'big') % 2_000_000_000 + 1
    return (
        "\t\t<record>\n"
        '\t\t\t<integer id="database_table_type" value="3"/>\n'
        f'\t\t\t<large id="db_unique_id" value="{club_uid}"/>\n'
        f'\t\t\t<unsigned id="property" value="{prop}"/>\n'
        f"{body}\n"
        f'\t\t\t<integer id="version" value="{VERSION}"/>\n'
        f'\t\t\t<integer id="db_random_id" value="{rand}"/>\n'
        "\t\t</record>\n"
    )


def debt_body() -> str:
    sd, sm, sy = START
    ed, em, ey = END
    return (
        '\t\t\t<list id="new_value">\n'
        '\t\t\t\t<record>\n'
        f'\t\t\t\t\t<integer id="cash" value="{PRINCIPAL}"/>\n'
        f'\t\t\t\t\t<integer id="sour" value="{SOURCE}"/>\n'
        f'\t\t\t\t\t<date id="stdt" day="{sd}" month="{sm}" year="{sy}" time="0"/>\n'
        f'\t\t\t\t\t<date id="endt" day="{ed}" month="{em}" year="{ey}" time="0"/>\n'
        f'\t\t\t\t\t<real id="inrt" value="{RATE}"/>\n'
        '\t\t\t\t</record>\n'
        '\t\t\t</list>'
    )


def process(xml_path: Path, apply: bool) -> int:
    root = ET.parse(xml_path).getroot()
    teams = collect_teams(root)
    if len(teams) != 32:
        print(f"ERROR 球队数 {len(teams)}，应为 32", file=sys.stderr)
        return 1

    dc = root.find('./list[@id="db_changes"]')
    for prop in (CDBT, CHDB):
        exists = [x for x in dc if (q := x.find('./unsigned[@id="property"]')) is not None and q.get('value') == prop]
        if exists:
            print(f"ERROR 文件里已有 {prop} 记录 {len(exists)} 条，先确认再写", file=sys.stderr)
            return 1

    raw = xml_path.read_text(encoding="utf-8")
    marker = "\n\t</list>\n</record>"
    idx = raw.rfind(marker)
    if idx < 0:
        print("ERROR 找不到 db_changes 结束标签", file=sys.stderr)
        return 1

    block = []
    for dbid in sorted(teams, key=int):
        club_uid = int(teams[dbid]) + CLUB_OFFSET
        block.append(render(club_uid, CDBT, debt_body()))
        block.append(render(club_uid, CHDB, '\t\t\t<boolean id="new_value" value="true"/>'))

    print(f"写入 {len(teams)} 队 × 2 字段 = {len(block)} 条记录")
    print(f"本金 {PRINCIPAL:,} / 来源 {SOURCE}(政府) / 利率 1% / {START[2]}-{END[2]}")
    if not apply:
        print("DRY-RUN：未写入。")
        return 0

    new_raw = raw[:idx + 1] + "".join(block) + raw[idx + 1:]
    check = ET.fromstring(new_raw)
    dc2 = check.find('./list[@id="db_changes"]')
    for prop, tag in ((CDBT, 'list'), (CHDB, 'boolean')):
        got = [x for x in dc2 if (q := x.find('./unsigned[@id="property"]')) is not None and q.get('value') == prop]
        print(f"校验 {prop}: {len(got)} 条")
        if len(got) != 32:
            print(f"ERROR {prop} 数量异常", file=sys.stderr)
            return 1

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup = xml_path.with_name(f"{xml_path.name}.bak_debt_{stamp}")
    shutil.copy2(xml_path, backup)
    with xml_path.open("w", encoding="utf-8", newline="") as f:
        f.write(new_raw)
    print(f"备份: {backup}")
    print(f"写入: {xml_path}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: python apply_club_debt.py <xml> [--apply]", file=sys.stderr)
        raise SystemExit(2)
    target = Path(sys.argv[1])
    if not target.exists():
        print(f"找不到文件: {target}", file=sys.stderr)
        raise SystemExit(2)
    raise SystemExit(process(target, "--apply" in sys.argv))
