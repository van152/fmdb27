"""把 544 名新职员的副职（PSJO）统一改成球探（mdbj/mdjz 码 9）。

只改 db_changes 中 property=1347635791 的记录，保持原文件的换行与缩进。
"""

from __future__ import annotations

import collections
import re
import shutil
import sys
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

PSJO_PROPERTY = "1347635791"
SCOUT_CODE = "9"

PROP_RE = re.compile(r'<unsigned id="property" value="' + PSJO_PROPERTY + r'"\s*/>')
NEW_VALUE_RE = re.compile(r'(<integer id="new_value" value=")([^"]*)("\s*/>)')


def process(xml_path: Path, apply: bool) -> int:
    raw = xml_path.read_text(encoding="utf-8")
    newline = "\r\n" if "\r\n" in raw else "\n"
    lines = raw.split(newline)

    old_values: collections.Counter[str] = collections.Counter()
    changed = 0
    in_record = False
    is_psjo = False
    has_new_value = False

    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped == "<record>":
            in_record = True
            is_psjo = False
            has_new_value = False
            continue
        if stripped == "</record>":
            if is_psjo and not has_new_value:
                print(f"WARN  行 {i+1}: PSJO 记录没有 new_value", file=sys.stderr)
            in_record = False
            continue
        if not in_record:
            continue
        if PROP_RE.search(line):
            is_psjo = True
            continue
        if is_psjo and 'id="new_value"' in line:
            m = NEW_VALUE_RE.search(line)
            if not m:
                print(f"WARN  行 {i+1}: new_value 不是整型: {line.strip()}", file=sys.stderr)
                has_new_value = True
                continue
            has_new_value = True
            old = m.group(2)
            old_values[old] += 1
            if old != SCOUT_CODE:
                lines[i] = NEW_VALUE_RE.sub(rf"\g<1>{SCOUT_CODE}\g<3>", line, count=1)
                changed += 1

    total = sum(old_values.values())
    print(f"PSJO 记录: {total}  需要修改: {changed}")
    print("改动前取值分布:", dict(sorted(old_values.items(), key=lambda kv: int(kv[0]))))

    if not apply:
        print("DRY-RUN：未写入。加 --apply 执行。")
        return 0
    if changed == 0:
        print("已经是目标状态，无需写入。")
        return 0

    new_raw = newline.join(lines)
    ET.fromstring(new_raw)  # 结构校验

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup = xml_path.with_name(f"{xml_path.name}.bak_psjo_scout_{stamp}")
    shutil.copy2(xml_path, backup)

    with xml_path.open("w", encoding="utf-8", newline="") as f:
        f.write(new_raw)
    print(f"备份: {backup}")
    print(f"写入: {xml_path} ({len(new_raw)} 字符)")
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: python apply_secondary_job_scout.py <xml> [--apply]", file=sys.stderr)
        raise SystemExit(2)
    target = Path(sys.argv[1])
    if not target.exists():
        print(f"找不到文件: {target}", file=sys.stderr)
        raise SystemExit(2)
    raise SystemExit(process(target, "--apply" in sys.argv))
