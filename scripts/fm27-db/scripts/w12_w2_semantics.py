#!/usr/bin/env python3
"""Assemble the auditable W12-2 NTC/NATION semantic inventory from validated W6 artifacts."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import sys
import fm27_config as cfg

TASK_DIR = cfg.SCRATCH_DIR / "w12_full_field_semantics" / "w2_ntc_nation"
SOURCE = cfg.SCRATCH_DIR / "w6_03_ntc_nation" / "out" / "ntc_nation_l3_delta.json"
EXTRA9 = cfg.SCRATCH_DIR / "w3_07_simple_vars_extra9" / "out" / "closure_summary.json"
HANDLER = TASK_DIR / "out" / "ntc_direct_handler_cases.json"
RUNTIME = TASK_DIR / "out" / "runtime_probe.json"
IDALIB = TASK_DIR / "out" / "idalib_decompilation.json"
LIVE = TASK_DIR / "out" / "live_memory_scan.json"
LIVE_PROFILE = TASK_DIR / "out" / "live_object_offset_profiles.json"
PLUGIN = TASK_DIR / "out" / "game_plugin_ntc_nation_probe.json"
XREF = TASK_DIR / "out" / "xref_expansion.json"
OUT = TASK_DIR / "out"
EXPECTED = {"server/9": 216, "client/9": 23, "server/10": 93, "client/10": 36}


def build() -> dict:
    src = json.loads(SOURCE.read_text(encoding="utf-8"))
    extra = json.loads(EXTRA9.read_text(encoding="utf-8"))
    handler = json.loads(HANDLER.read_text(encoding="utf-8")) if HANDLER.exists() else None
    runtime = json.loads(RUNTIME.read_text(encoding="utf-8")) if RUNTIME.exists() else None
    idalib = json.loads(IDALIB.read_text(encoding="utf-8")) if IDALIB.exists() else None
    live = json.loads(LIVE.read_text(encoding="utf-8")) if LIVE.exists() else None
    live_profile = json.loads(LIVE_PROFILE.read_text(encoding="utf-8")) if LIVE_PROFILE.exists() else None
    plugin = json.loads(PLUGIN.read_text(encoding="utf-8")) if PLUGIN.exists() else None
    xref = json.loads(XREF.read_text(encoding="utf-8")) if XREF.exists() else None
    columns = src["columns"]
    counts = {}
    for table, total in EXPECTED.items():
        rows = [x for x in columns if x["table"] == table]
        if len(rows) != total:
            raise ValueError(f"{table}: expected {total} inventory entries, got {len(rows)}")
        counts[table] = {s: sum(x["status"] == s for x in rows) for s in ("named", "internal_persisted_field", "held")}
    return {
        "schema_id": "fm27.w12.w2.ntc_nation_semantics",
        "schema_version": 1,
        "database_version": 4000,
        "evidence_level": "inherited L1/L2/L3 per field; L4 read-only object snapshots captured; no per-field L4 wire alignment",
        "L4": 1 if live and live.get("scan") else 0,
        "L4_scope": "vtable-matched runtime objects; bounded read-only snapshots only", 
        "completion": "partial; this inventory is the W6 delta/remaining set, not a reconstruction of the earlier baseline columns", 
        "sources": {
            "ntc_nation": "scratch/w6_03_ntc_nation/out/ntc_nation_l3_delta.json",
            "table_extra_9": "scratch/w3_07_simple_vars_extra9/out/closure_summary.json",
            "ntc_nation_editor_sha256": src.get("editor_sha256"),
        },
        "coverage": {"delta_inventory": counts, "full_table_totals_from_w6": src["coverage"]},
        "columns": columns,
        "direct_ntc_handler_cases": handler,
        "runtime_probe": runtime,
        "fresh_idalib_decompilation": idalib,
        "live_memory_scan": live,
        "live_ntc_offset_profiles": live_profile,
        "game_plugin_probe": plugin,
        "idalib_xref_expansion": xref,
        "table_extra_9": {
            "server": {"status": extra.get("server/table_extra_9", {}).get("status", "unknown"), **extra.get("server/table_extra_9", {})},
            "client": {"status": "held", "reason": "No client/table_extra_9 closure artifact was found in the inspected W3-07 outputs; field decomposition unavailable."},
            "field_semantics": [],
        },
        "limitations": [
            "The 192 server/9, 3 client/9, 54 server/10 and 12 client/10 held columns remain unresolved; their source records retain wire widths, offsets, sample bytes and blocking VAs where available.",
            "The 21 NTC internal offsets >=0x7b6 were not individually semantically resolved here. Do not infer gameplay meaning from a read site alone.",
            "Ne11, Neu1, TCng and TCsn are not promoted to meanings absent a verified owner-scoped property/read-write chain.",
            "L4 scan captured only the first 32 NTC/NATION objects in the live process; no per-field wire-to-runtime comparison or target-country classification was completed.",
            "table_extra_9 remains held as a polymorphic container at offset 551 (server); per-field semantics and client layout are not established.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selftest", action="store_true", help="validate source inventory without writing outputs")
    args = parser.parse_args()
    try:
        result = build()
        if args.selftest:
            print("selftest: inventory counts valid")
            return 0
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / "ntc_nation_full_semantics.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return 0
    except Exception as exc:
        print(f"fatal: {exc}", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
