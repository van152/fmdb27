"""Remove db_changes records for the four orphaned summer competitions.

The spring stage reuses the spring storage competition; the summer stage was
deleted, so these are now dead:
  * 8 property rows x 4 summer named competitions (cnam/csnm/c3ln/cnti/cext/dbty/levl/crep)
  * 1 ccti row x 4 summer storage competitions (2000341011 etc.)
  * 1 ADDR row x 4 registering each summer named competition

Everything else is copied byte-for-byte (UTF-8 BOM, CRLF).
"""
from __future__ import annotations

import re
import sys
from collections import Counter

SRC = r"<work-root>/fm24/scratch/merge_spring_summer/世界0.3.6-合并春夏-v1.xml"
DST = r"<work-root>/fm24/scratch/merge_spring_summer/世界0.3.6-合并春夏-v2.xml"

SUMMER_NAMED = {
    "8591399225092917267",
    "8591399233682851861",
    "8591399242272786455",
    "8591399250862721049",
}
SUMMER_STORAGE = {
    "8591399225092916305",
    "8591399233682850899",
    "8591399242272785494",
    "8591399250862720089",
}


def field(block: list[str], name: str) -> str | None:
    for line in block:
        m = re.search(r'id="' + re.escape(name) + r'" value="([^"]*)"', line)
        if m:
            return m.group(1)
    return None


def main() -> int:
    with open(SRC, "rb") as fh:
        raw = fh.read()
    text = raw.decode("utf-8-sig")
    lines = text.splitlines(keepends=True)

    in_db = False
    db_end = None
    blocks: list[tuple[int, int]] = []
    for i, line in enumerate(lines):
        stripped = line.rstrip("\r\n")
        if stripped == '\t<list id="db_changes">':
            in_db = True
            continue
        if not in_db:
            continue
        if stripped == "\t</list>":
            db_end = i
            break
        if stripped == "\t\t<record>":
            start = i
            depth = 1
            j = i + 1
            while j < len(lines) and depth > 0:
                s = lines[j].rstrip("\r\n")
                if s == "\t\t<record>":
                    depth += 1
                elif s == "\t\t</record>":
                    depth -= 1
                j += 1
            blocks.append((start, j))
    if db_end is None:
        raise SystemExit("db_changes end not found")

    drop: list[tuple[int, int, str]] = []
    for start, end in blocks:
        block = lines[start:end]
        table = field(block, "database_table_type")
        uid = field(block, "db_unique_id")
        prop = field(block, "property")
        reason = None
        if table == "25" and uid in SUMMER_NAMED:
            reason = f"table25 named {uid}"
        elif table == "25" and uid in SUMMER_STORAGE:
            reason = f"table25 storage {uid}"
        elif table == "55" and prop == "1094992978":
            joined = "".join(block)
            m = re.search(
                r'<record id="new_value">.*?<integer id="database_table_type" value="(\d+)"/>.*?'
                r'<large id="db_unique_id" value="(\d+)"/>',
                joined,
                re.S,
            )
            if m and m.group(1) == "25" and m.group(2) in SUMMER_NAMED:
                reason = f"ADDR -> {m.group(2)}"
        if reason:
            drop.append((start, end, reason))

    drop_at = {s: e for s, e, _ in drop}
    out: list[str] = []
    i = 0
    while i < len(lines):
        if i in drop_at:
            i = drop_at[i]
            continue
        out.append(lines[i])
        i += 1

    if len(drop) != 40:
        raise SystemExit(f"expected 40 dropped records, got {len(drop)}")
    if any(uid in "".join(out) for uid in SUMMER_NAMED | SUMMER_STORAGE):
        raise SystemExit("orphan id still present after cleanup")

    with open(DST, "w", encoding="utf-8-sig", newline="") as fh:
        fh.write("".join(out))

    print(f"source lines: {len(lines)}")
    print(f"dropped records: {len(drop)}")
    print(f"output lines:   {len(out)}")
    print(f"output bytes:   {len((''.join(out)).encode('utf-8-sig'))}")
    print("drop reasons:", dict(Counter(r for _, _, r in drop)))
    for s, e, r in drop:
        print(f"  lines {s + 1}-{e}: {r}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
