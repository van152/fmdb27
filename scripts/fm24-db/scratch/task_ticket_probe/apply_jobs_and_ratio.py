"""0.38：主职换成目标 17 岗位，副职按 12 球探 + 5 招募分析师 分配。

- 主职替换：102->1, 104->38, 106->55, 251->8, 172->239, 173->262
- 副职：每队 17 人里 5 人 243（招募分析师），其余 12 人 9（球探）
- 清理编辑器暴露码时留下的两条 odvl 影子记录
"""

from __future__ import annotations

import collections
import re
import shutil
import sys
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

PCJO = "1346587215"
PSJO = "1347635791"
PCTI = "1348695145"

PCJO_MAP = {"102": "1", "104": "38", "106": "55", "251": "8", "172": "239", "173": "262"}
SCOUT = "9"
ANALYST = "243"
ANALYST_PER_CLUB = 5

NEW_CLUB_MIN, NEW_CLUB_MAX = 2001250001, 2001250032
GHOST_IDS = {"8599599657692479119", "8599599653397511822"}

TARGET_CODES = {"1", "2", "4", "5", "6", "8", "26", "34", "36", "38", "55", "100", "157", "239", "243", "245", "262"}


def load_model(root: ET.Element):
    dc = root.find('./list[@id="db_changes"]')

    def recs(h):
        return [x for x in dc if (q := x.find('./unsigned[@id="property"]')) is not None and q.get('value') == h]

    def person(x):
        return x.find('./large[@id="db_unique_id"]').get('value')

    pc, ps = {}, {}
    for x in recs(PCJO):
        e = x.find('./integer[@id="new_value"]')
        if e is not None:
            pc[person(x)] = e.get('value')
    for x in recs(PSJO):
        e = x.find('./integer[@id="new_value"]')
        if e is not None:
            ps[person(x)] = e.get('value')

    club = {}
    for x in recs(PCTI):
        nv = x.find('./record[@id="new_value"]')
        if nv is None:
            continue
        c = nv.find('./integer[@id="DBID"]')
        if c is not None:
            club[person(x)] = c.get('value')
    return dc, pc, ps, club


def split_blocks(lines: list[str]):
    """返回 [(start, end)]，end 为 </record> 行号。"""
    blocks = []
    start = None
    for i, line in enumerate(lines):
        s = line.strip()
        if s == "<record>":
            start = i
        elif s == "</record>" and start is not None:
            blocks.append((start, i))
            start = None
    return blocks


def block_field(lines, start, end, tag, fid):
    pat = re.compile(r'<' + tag + r' id="' + re.escape(fid) + r'" value="([^"]*)"')
    for i in range(start, end + 1):
        m = pat.search(lines[i])
        if m:
            return i, m.group(1)
    return None, None


def process(xml_path: Path, apply: bool) -> int:
    root = ET.parse(xml_path).getroot()
    _, pc, ps, club = load_model(root)

    raw = xml_path.read_text(encoding="utf-8")
    newline = "\r\n" if "\r\n" in raw else "\n"
    lines = raw.split(newline)
    blocks = split_blocks(lines)

    # 主职目标
    new_pc = {}
    for pid, code in pc.items():
        cid = club.get(pid)
        if cid is None or not (NEW_CLUB_MIN <= int(cid) <= NEW_CLUB_MAX):
            continue
        new_pc[pid] = PCJO_MAP.get(code, code)

    # 每队挑 5 人做招募分析师
    by_club = collections.defaultdict(list)
    for pid in new_pc:
        by_club[club[pid]].append(pid)
    analyst_ids = set()
    for cid, pids in by_club.items():
        pids.sort(key=lambda p: int(p))
        picked = 0
        for pid in pids:
            if picked >= ANALYST_PER_CLUB:
                break
            if new_pc[pid] == ANALYST:
                continue
            analyst_ids.add(pid)
            picked += 1

    # 逐块改写
    drop_ranges = []
    edits = 0
    for start, end in blocks:
        _, pid = block_field(lines, start, end, "large", "db_unique_id")
        if pid in GHOST_IDS:
            drop_ranges.append((start, end))
            continue
        _, prop = block_field(lines, start, end, "unsigned", "property")
        if prop not in (PCJO, PSJO) or pid is None:
            continue
        idx, old = block_field(lines, start, end, "integer", "new_value")
        if idx is None:
            continue
        if prop == PCJO:
            new = new_pc.get(pid)
        else:
            if pid not in new_pc:
                continue
            new = ANALYST if pid in analyst_ids else SCOUT
        if new is not None and new != old:
            lines[idx] = re.sub(r'(<integer id="new_value" value=")[^"]*(")', rf'\g<1>{new}\g<2>', lines[idx], count=1)
            edits += 1

    drop_lines = set()
    for a, b in drop_ranges:
        drop_lines.update(range(a, b + 1))
    out_lines = [l for i, l in enumerate(lines) if i not in drop_lines]

    print(f"删除影子记录块: {len(drop_ranges)} 条 ({len(drop_lines)} 行)")
    print(f"改写字段: {edits}")
    print(f"主职分布: {dict(sorted(collections.Counter(new_pc.values()).items(), key=lambda kv: int(kv[0])))}")
    print(f"副职分布: 球探 {len(new_pc) - len(analyst_ids)} / 招募分析师 {len(analyst_ids)}")

    if not apply:
        print("DRY-RUN：未写入。")
        return 0

    new_raw = newline.join(out_lines)
    check = ET.fromstring(new_raw)

    # 复核
    _, pc2, ps2, club2 = load_model(check)
    bad_pc = {p: c for p, c in pc2.items() if c not in TARGET_CODES}
    if bad_pc:
        print(f"ERROR 主职出现目标外码: {bad_pc}", file=sys.stderr)
        return 1
    if collections.Counter(ps2.values()) != collections.Counter({SCOUT: 384, ANALYST: 160}):
        print(f"ERROR 副职分布异常: {collections.Counter(ps2.values())}", file=sys.stderr)
        return 1
    per_club = collections.Counter()
    for pid, cid in club2.items():
        if NEW_CLUB_MIN <= int(cid) <= NEW_CLUB_MAX and ps2.get(pid) == ANALYST:
            per_club[cid] += 1
    if len(per_club) != 32 or set(per_club.values()) != {ANALYST_PER_CLUB}:
        print(f"ERROR 每队招募分析师数不为 5: {collections.Counter(per_club.values())}", file=sys.stderr)
        return 1

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup = xml_path.with_name(f"{xml_path.name}.bak_jobs_17_{stamp}")
    shutil.copy2(xml_path, backup)
    with xml_path.open("w", encoding="utf-8", newline="") as f:
        f.write(new_raw)
    print(f"备份: {backup}")
    print(f"写入: {xml_path}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: python apply_jobs_and_ratio.py <xml> [--apply]", file=sys.stderr)
        raise SystemExit(2)
    target = Path(sys.argv[1])
    if not target.exists():
        print(f"找不到文件: {target}", file=sys.stderr)
        raise SystemExit(2)
    raise SystemExit(process(target, "--apply" in sys.argv))
