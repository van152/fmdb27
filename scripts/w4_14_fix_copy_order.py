#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Move COPY change records before the target person's first attribute record.

The editor applies records in order.  A COPY record must precede attributes for
its target; otherwise template values can overwrite the requested attributes.
"""
import argparse
import re
from pathlib import Path

COPY_PROP = "1129271385"


def find_blocks(lines):
    """Return (start, end, template_uid, target_uid) for outer COPY records."""
    found = []
    index = 0
    while index < len(lines):
        if lines[index].startswith("\t\t<record>") and not lines[index].startswith("\t\t<record id="):
            end = index + 1
            while end < len(lines) and not lines[end].startswith("\t\t</record>"):
                end += 1
            if end < len(lines):
                block = "".join(lines[index:end + 1])
                if f'value="{COPY_PROP}"' in block:
                    uids = re.findall(r'\t{4}<large id="db_unique_id" value="(\d+)"\s*/>', block)
                    if len(uids) >= 2:
                        found.append((index, end, int(uids[0]), int(uids[1])))
                index = end + 1
                continue
        index += 1
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--in", dest="inp", type=Path, required=True)
    parser.add_argument("--out", dest="out", type=Path, required=True)
    args = parser.parse_args()
    lines = args.inp.read_text(encoding="utf-8").splitlines(keepends=True)
    copies = find_blocks(lines)
    by_target = {}
    for start, end, template, target in copies:
        by_target.setdefault(target, []).append((start, end, template))
    moves = []
    for target, entries in by_target.items():
        first_copy = min(entry[0] for entry in entries)
        attribute = next((i for i, line in enumerate(lines)
                          if f'<large id="db_unique_id" value="{target}"' in line
                          and i > first_copy), None)
        if attribute is not None:
            for start, end, template in entries:
                if start > attribute:
                    moves.append((start, end, target))
    moved = {target: [] for _, _, target in moves}
    for start, end, target in moves:
        moved[target].extend(lines[start:end + 1])
    for start, end, _ in sorted(moves, reverse=True):
        del lines[start:end + 1]
    # Re-scan after deletion and insert each COPY immediately before its target.
    for target, block in moved.items():
        position = next((i for i, line in enumerate(lines)
                         if f'<large id="db_unique_id" value="{target}"' in line), None)
        if position is None:
            raise SystemExit(f"Target UID disappeared while reordering: {target}")
        lines[position:position] = block
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("".join(lines), encoding="utf-8")
    print(f"Output: {args.out}; moved {len(moves)} COPY records")


if __name__ == "__main__":
    main()
