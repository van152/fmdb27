#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build a conservative RTTI/string RVA index for O8 (read-only PE inspection)."""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

import fm27_config as cfg
sys.path.insert(0, str(cfg.ROOT / "tools" / "game_engine" / "lib"))
from x64_static_probe import PEImage

PATTERNS = {
    "transfer": re.compile(r"TRANSFER|LOAN|CONTRACT|WAGE|SALARY|BUY_BACK|INSTALLMENT|FUTURE_TRANSFER", re.I),
    "scouting": re.compile(r"SCOUT|SCOUTED|SCOUTING|REPUTATION|PERSON_VALUE|PERSON_WAGE", re.I),
    "youth_regen": re.compile(r"YOUTH|REGENERATION|FUTURE_REGEN|ACADEMY", re.I),
    "finance_ffp": re.compile(r"FINANC|FFP|SALARY_CAP|BUDGET|DEBT|MORTGAGE", re.I),
}

def build(path: Path) -> dict:
    pe = PEImage(path)
    digest = hashlib.sha256(pe.data).hexdigest()
    out = []
    # Conservatively index printable ASCII sequences. RVA is derived from PE section mapping.
    for m in re.finditer(rb"[ -~]{8,}\x00", pe.data):
        raw = m.group()[:-1]
        try:
            text = raw.decode("ascii")
        except UnicodeDecodeError:
            continue
        if not (text.startswith(".?AV") or text.startswith(".?AU") or any(p.search(text) for p in PATTERNS.values())):
            continue
        sec = next((s for s in pe.sections if int(s["raw_offset"]) <= m.start() < int(s["raw_offset"]) + int(s["raw_size"])), None)
        if sec is None:
            continue
        rva = int(sec["virtual_address"]) + m.start() - int(sec["raw_offset"])
        # Keep only relevant strings/classes; avoid collecting unrelated RTTI wholesale.
        tags = [k for k, p in PATTERNS.items() if p.search(text)]
        if not tags:
            continue
        is_rtti = text.startswith((".?AV", ".?AU"))
        out.append({"rva": f"0x{rva:X}", "va": f"0x{pe.image_base + rva:X}",
                    "section": str(sec["name"]), "kind": "rtti_type_descriptor" if is_rtti else "ascii_string",
                    "name": text, "topics": tags,
                    "evidence_limit": "Name/string occurrence only; not a function entry or proof of algorithm semantics."})
    # Deduplicate exact RVA entries; stable sort by RVA.
    unique = {row["rva"]: row for row in out}
    rows = sorted(unique.values(), key=lambda x: int(x["rva"], 16))
    return {"format": "o8-static-rva-index-v1", "binary": path.name,
            "sha256": digest, "image_base": f"0x{pe.image_base:X}",
            "size_of_image": f"0x{pe.size_of_image:X}",
            "sections": [{"name": s["name"], "rva": f"0x{int(s['virtual_address']):X}",
                          "raw_size": int(s["raw_size"])} for s in pe.sections],
            "evidence_class": "L3 static binary string/RTTI evidence; no disassembly/decompilation performed",
            "entries": rows,
            "counts": {"entries": len(rows), "rtti": sum(x["kind"] == "rtti_type_descriptor" for x in rows),
                       **{k: sum(k in x["topics"] for x in rows) for k in PATTERNS}}}

def selftest() -> bool:
    pe = PEImage(cfg.GAME_PLUGIN_DLL)
    return pe.image_base > 0 and pe.size_of_image > 0 and bool(pe.sections)

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--selftest", action="store_true", help="validate PE parser against configured game_plugin.dll")
    ap.add_argument("--output", type=Path, default=cfg.SCRATCH_DIR / "w8_deep_overnight" / "o8_transfer_ai_finance_regen" / "out" / "rva_index.json")
    args = ap.parse_args()
    try:
        if args.selftest:
            if not selftest():
                print("FAIL: PE selftest", file=sys.stderr); return 1
            print("PASS: PE header/sections readable (read-only)"); return 0
        result = build(cfg.GAME_PLUGIN_DLL)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"wrote {args.output}: {result['counts']}")
        return 0
    except Exception as exc:
        print(f"fatal: {exc}", file=sys.stderr); return 2

if __name__ == "__main__":
    raise SystemExit(main())
