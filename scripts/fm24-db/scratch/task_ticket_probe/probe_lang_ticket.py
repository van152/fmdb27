#!/usr/bin/env python3
"""Scan FM24 2400/2430 localization archives for ticket-price / attendance UI text.

Read-only: opens lang_db_2400.dat and scratch/data/lang_update_db.dat, decodes
every localization member with the repository-verified t143 decoder, and keeps
only strings whose text matches the ticket / attendance keyword set.

Evidence level: L3 (shipped resource text, verbatim, no interpretation).
Outputs: scratch/task_ticket_probe/lang_ticket_strings.json
"""
from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import fm24_config as cfg  # noqa: E402

cfg.ensure_vendor()
sys.path.insert(0, str(ROOT / "scripts"))
import t143_lang_db as L  # noqa: E402

OUT = ROOT / "scratch" / "task_ticket_probe"
OUT.mkdir(parents=True, exist_ok=True)

# Keyword families. Each hit keeps the exact matched family so the report can
# distinguish "ticket price" wording from generic "price" wording.
KEYWORDS = {
    "ticket": re.compile(r"ticket", re.I),
    "attendance": re.compile(r"attendance|turnout|crowd of", re.I),
    "gate": re.compile(r"gate receipt|gate money|matchday income|gate income", re.I),
    "price": re.compile(r"price|pricing", re.I),
}


def classify(text: str) -> list[str]:
    return [name for name, rx in KEYWORDS.items() if rx.search(text)]


def main() -> int:
    sources = [
        ("lang_db_2400", cfg.LANG_DB_DAT, "lang_db", 0x0DEF),
        ("lang_update_db", cfg.DATA_DIR / "lang_update_db.dat", "lang_update_db", 0x0DF1),
    ]
    for _, path, _, _ in sources:
        if not path.exists():
            print(f"MISSING: {path}", file=sys.stderr)
            return 2

    try:
        langs, _, _ = L.core_indexes()
    except Exception as exc:  # language labels are a nicety, not a blocker
        print(f"note: language labels unavailable ({exc})", file=sys.stderr)
        langs = {}

    archives = [L.LanguageArchive(src) for src in sources]
    hits = []
    per_member = []
    for ar in archives:
        for (lid, tid), entry in sorted(ar.entries.items(), key=lambda kv: (kv[0][0], -1 if kv[0][1] is None else kv[0][1])):
            raw = ar.payload(entry)
            collected = []

            def visit(key, offset, fields, _lid=lid, _tid=tid, _ar=ar, _collected=collected):
                for idx, val in enumerate(fields):
                    if not isinstance(val, str) or not val:
                        continue
                    fams = classify(val)
                    if not fams:
                        continue
                    _collected.append(dict(
                        key=key, offset=offset, field_index=idx,
                        families=fams, text=val))
                    hits.append(dict(
                        archive=_ar.label, language_id=_lid, language=langs.get(_lid),
                        table_type=_tid, member=entry["path"],
                        key=key, offset=offset, field_index=idx,
                        families=fams, text=val))

            L.decode(raw, tid, ar.header, visit=visit)
            if collected:
                per_member.append(dict(
                    archive=ar.label, member=entry["path"],
                    language_id=lid, table_type=tid, hits=len(collected)))

    result = dict(
        evidence_level="L3",
        source="FM24 shipped localization archives (read-only)",
        archives=[dict(label=a.label, path=str(a.path),
                       sha256=a.metadata()["sha256"], bytes=len(a.data)) for a in archives],
        keyword_families={k: v.pattern for k, v in KEYWORDS.items()},
        totals=dict(hits=len(hits),
                    members_with_hits=len(per_member),
                    by_family={name: sum(1 for h in hits if name in h["families"])
                               for name in KEYWORDS}),
        members=per_member,
        hits=hits,
    )
    text = json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    (OUT / "lang_ticket_strings.json").write_text(text, encoding="utf-8", newline="\n")
    print(f"hits={len(hits)} members_with_hits={len(per_member)}")
    for name, count in result["totals"]["by_family"].items():
        print(f"  {name}: {count}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
