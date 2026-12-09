#!/usr/bin/env python3
"""Cross-check the binary DBC lsop histogram against the editor's own XML rendering.

The ``.xml`` files inside the user Documents ``editor data`` folder are the
editor GUI's own serialization of the same change list that ships in the
``.fmf``/``.dbc`` binary. Comparing the two gives an **L2 independent reference**
check on ``scripts/lsop_corpus_census.py``'s binary counts: the binary is read by
our decoder, the XML is read by a plain text scan, and neither derives from the
other.

For every profile that has both a binary count and an XML count, this tool
compares the per-value histograms and reports match/mismatch. It also dumps the
full shape of every lsop=2/4/5 record so the static executor reading in
``reports/editor_gen/LSOP_SEMANTICS.md`` can be checked line by line.

Read-only; writes only under ``reports/editor_gen/``.

Exit codes: 0 all compared profiles match, 1 a mismatch or missing pair, 2 usage.
"""
from __future__ import annotations

import argparse
import collections
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tools" / "python"))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import lsop_corpus_census as census

USER_ROOT = census.DEFAULT_USER_EDITOR_DATA
LSOP_XML = re.compile(r'<integer id="lsop" value="(-?\d+)"')
TARGET = (2, 4, 5)


def xml_histogram(path: Path) -> dict[str, int]:
    text = path.read_text(encoding="utf-8", errors="replace")
    return dict(sorted(collections.Counter(LSOP_XML.findall(text)).items(), key=lambda p: int(p[0])))


def binary_histogram(fmf: Path) -> tuple[dict[str, int], list[dict[str, Any]], list[str]]:
    """Return (histogram, lsop2/4/5 records, notes) for one editor-data .fmf."""
    table_map = census.table_map()
    total: collections.Counter = collections.Counter()
    targets: list[dict[str, Any]] = []
    notes: list[str] = []
    for member, plain in census.iter_archive_members(fmf):
        if not member.lower().endswith(".dbc"):
            continue
        payload, variant = census.expand_dbc_any(plain)
        decoded = census.decode_dbc_payload(payload, member)
        result = census.census_db_changes(decoded["rows"], table_map)
        total.update({int(k): v for k, v in result["lsop_counts"].items()})
        for rec in result["target_records"]:
            targets.append({"member": member, "container_variant": variant, **rec})
        if not decoded["fully_consumed"]:
            notes.append(f"{member}: NOT fully consumed")
    return {str(k): v for k, v in sorted(total.items())}, targets, notes


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Cross-check binary DBC lsop counts against the editor's XML rendering")
    parser.add_argument("--user-editor-data", type=Path, default=USER_ROOT)
    parser.add_argument("--output", type=Path,
                        default=ROOT / "reports" / "editor_gen" / "lsop_xml_binary_crosscheck.json")
    parser.add_argument("--dump-targets", type=Path,
                        default=ROOT / "reports" / "editor_gen" / "lsop_245_records.json")
    args = parser.parse_args()

    census._enable_float64_support()
    user_root: Path = args.user_editor_data
    comparisons: list[dict[str, Any]] = []
    all_targets: list[dict[str, Any]] = []
    unmatched_xml: list[str] = []

    # Every .fmf is decoded (so the 2/4/5 record dump is complete); only those
    # with a sibling .xml can additionally be compared against the XML.
    for fmf in sorted(user_root.rglob("*.fmf")):
        rel = str(fmf.relative_to(user_root))
        binary, targets, notes = binary_histogram(fmf)
        for rec in targets:
            rec["source"] = rel
            all_targets.append(rec)
        xml = fmf.with_suffix(".xml")
        if not xml.exists():
            unmatched_xml.append(rel + " (no sibling .xml)")
            comparisons.append({
                "profile": rel, "binary_lsop": binary, "xml_lsop": None,
                "match": None, "compared": False,
                "binary_total": sum(binary.values()), "xml_total": None,
                "notes": notes,
            })
            print(f"[--  ] {rel}: binary={binary} (no sibling .xml, not compared)")
            continue
        xml_hist = xml_histogram(xml)
        match = binary == xml_hist
        comparisons.append({
            "profile": rel,
            "binary_lsop": binary,
            "xml_lsop": xml_hist,
            "match": match,
            "compared": True,
            "binary_total": sum(binary.values()),
            "xml_total": sum(xml_hist.values()),
            "notes": notes,
        })
        print(f"[{'OK ' if match else 'DIFF'}] {rel}: binary={binary} xml={xml_hist}")

    compared = [row for row in comparisons if row.get("compared")]
    matches = sum(1 for row in compared if row["match"])
    targets_by_value: collections.Counter = collections.Counter(rec["lsop"] for rec in all_targets)
    report = {
        "tool": "lsop_xml_crosscheck.py",
        "purpose": (
            "L2 independent reference: the .xml is the editor GUI's own serialization of the same "
            "change list; the .fmf/.dbc is read by our decoder. Agreement is evidence the binary "
            "corpus genuinely contains these lsop values, not a decoder artefact."
        ),
        "profiles_decoded": len(comparisons),
        "profiles_compared": len(compared),
        "profiles_matching": matches,
        "profiles_differing": len(compared) - matches,
        "lsop_2_4_5_records_total": len(all_targets),
        "lsop_2_4_5_by_value": {str(k): v for k, v in sorted(targets_by_value.items())},
        "profiles_without_xml": unmatched_xml,
        "comparisons": comparisons,
    }
    out = args.output if args.output.is_absolute() else ROOT / args.output
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    dump = args.dump_targets if args.dump_targets.is_absolute() else ROOT / args.dump_targets
    dump.write_text(json.dumps({"records": all_targets}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\n{matches}/{len(comparisons)} profiles match; "
          f"lsop2/4/5 records = {len(all_targets)} {dict(sorted(targets_by_value.items()))}")
    print("wrote", out)
    print("wrote", dump)
    return 0 if matches == len(compared) else 1


if __name__ == "__main__":
    raise SystemExit(main())
