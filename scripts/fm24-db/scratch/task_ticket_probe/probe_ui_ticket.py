#!/usr/bin/env python3
"""Extract ticket-price / attendance UI strings from the FM24 English UI file.

The UI language file (shared/languages/english.ltc) is a length-prefixed
string table. This probe walks it structurally: each entry is
[u32 byte length][UTF-8 bytes], and it keeps the entries whose text matches
the ticket / attendance keyword set.

Read-only. Evidence level: L3 (shipped game UI text, verbatim).
Outputs: scratch/task_ticket_probe/ui_ticket_strings.json
"""
from __future__ import annotations

import json
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import fm24_config as cfg  # noqa: E402

OUT = ROOT / "scratch" / "task_ticket_probe"
SRC = OUT / "extracted" / "english.ltc"

U32 = struct.Struct("<I")

KEYWORDS = {
    "ticket_price": re.compile(r"ticket price|ticketprices|ticket_prices|pricing", re.I),
    "gate": re.compile(r"gate receipt|gate money|gate income|matchday", re.I),
    "attendance": re.compile(r"attendance|turnout|expected crowd|how many fans", re.I),
    "season_ticket": re.compile(r"season ticket", re.I),
    "fans_willing": re.compile(r"willingness to pay|willing to pay|price sensitivity|"
                                r"fans'? (?:will|won't|would)|priced out|afford", re.I),
    "ratio": re.compile(r"ticket price ratio|price ratio", re.I),
}


def classify(text: str) -> list[str]:
    return [name for name, rx in KEYWORDS.items() if rx.search(text)]


def walk_strings(data: bytes):
    """Yield (offset, text) for every length-prefixed UTF-8 string in the file."""
    n = len(data)
    i = 0
    while i + 4 <= n:
        (length,) = U32.unpack_from(data, i)
        if length == 0 or length > 0x10000 or i + 4 + length > n:
            i += 1
            continue
        raw = data[i + 4:i + 4 + length]
        if all(0x20 <= b < 0x7F or b in (9, 10, 13) or b >= 0x80 for b in raw):
            try:
                text = raw.decode("utf-8")
            except UnicodeDecodeError:
                i += 1
                continue
            if text.strip():
                yield i, text
        i += 4 + length


def main() -> int:
    if not SRC.exists():
        print(f"missing {SRC}; extract english.ltc first", file=sys.stderr)
        return 2
    data = SRC.read_bytes()
    hits = []
    for off, text in walk_strings(data):
        fams = classify(text)
        if not fams:
            continue
        hits.append(dict(offset=off, families=fams, text=text))

    # Deduplicate while preserving order.
    seen = set()
    uniq = []
    for h in hits:
        if h["text"] in seen:
            continue
        seen.add(h["text"])
        uniq.append(h)

    result = dict(
        evidence_level="L3",
        source="FM24 shared/languages/english.ltc (read-only, never executed)",
        source_bytes=len(data),
        keyword_families={k: v.pattern for k, v in KEYWORDS.items()},
        totals=dict(hits=len(hits), unique=len(uniq),
                    by_family={name: sum(1 for h in uniq if name in h["families"])
                               for name in KEYWORDS}),
        hits=uniq)
    (OUT / "ui_ticket_strings.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8", newline="\n")
    print(f"hits={len(hits)} unique={len(uniq)}")
    for name, count in result["totals"]["by_family"].items():
        print(f"  {name}: {count}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
