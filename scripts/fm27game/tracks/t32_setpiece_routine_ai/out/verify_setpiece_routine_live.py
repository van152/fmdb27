#!/usr/bin/env python3
"""Read-only artifact/snapshot verifier; does not attach to or alter fm.exe.

Run from any directory. PASS means the supplied static catalog and historical
PID 29412 sample artifacts are internally consistent, not that a fresh live
process read was made.
"""
from __future__ import annotations
import json
from pathlib import Path

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]
WORK = ROOT / "work" / "t32_sp"

def check(name, condition, detail):
    return {"name": name, "passed": bool(condition), "detail": detail}

def main():
    catalog = json.loads((OUT / "setpiece_routine_ai_catalog.json").read_text(encoding="utf-8"))
    checks = []
    ids = {k: v.get("routine_type_id") for k, v in catalog["routines"].items()}
    concrete = {k: v for k, v in ids.items() if v is not None}
    checks.append(check("routine_type_ids", len(concrete) == 9 and set(concrete.values()) == set(range(1, 10)) and
                        ids.get("DEFEND_CORNER_ROUTINE") is None,
                        "9 routine IDs 1..9 verified; defensive-corner ID explicitly unresolved"))
    wl = catalog["instruction_adder"]["per_kind_whitelist"]
    consistency = all(v.get("count_consistent") and v.get("header_count") == len(v.get("allowed_values", [])) for v in wl.values())
    checks.append(check("instruction_whitelists", len(wl) == 8 and consistency,
                        "8 numeric whitelists; serialized header counts agree"))
    checks.append(check("record_layout", catalog["object_layout"].get("slot_count") == 8 and
                        catalog["object_layout"].get("slot_stride") == 0x20 and
                        catalog["object_layout"].get("fields", [])[2].get("offset") == "0x118",
                        "8 slots, 0x20 stride, stream vector at +0x118"))
    checks.append(check("scoring_core_reference", catalog.get("taker_selection", {}).get("scoring_core", {}).get("rva") == "0x126D360",
                        "catalog points to inspected candidate scoring core RVA 0x126D360"))
    checks.append(check("scope_caveats", bool(catalog.get("evidence_scope", {}).get("not_proven")) and
                        catalog.get("live_snapshot", {}).get("fresh_read_performed") is False,
                        "unproven tactical semantics declared; no fresh live read claimed"))
    expected = {"live_slot0.json": (29412, 32), "live_stream.json": (29412, 16), "live_defcorner.json": (29412, 352)}
    for filename, (pid, size) in expected.items():
        try:
            sample = json.loads((WORK / filename).read_text(encoding="utf-8"))
            ok = sample.get("pid") == pid and sample.get("size") == size and len(bytes.fromhex(sample["hex"])) == size
            detail = f"captured PID={sample.get('pid')} size={sample.get('size')} hex_bytes={len(bytes.fromhex(sample['hex']))}"
        except Exception as e:
            ok, detail = False, f"sample unavailable/invalid: {e}"
        checks.append(check("snapshot_" + filename, ok, detail))
    # Captured slot and stream values are read-only snapshots; assert the exact prefix only.
    slot = json.loads((WORK / "live_slot0.json").read_text(encoding="utf-8"))
    stream = json.loads((WORK / "live_stream.json").read_text(encoding="utf-8"))
    checks.append(check("snapshot_prefixes", bytes.fromhex(slot["hex"])[:8] == bytes.fromhex("09080a0603040000") and
                        bytes.fromhex(stream["hex"])[:4] == bytes.fromhex("00020127"),
                        "captured slot/stream prefixes match archived records"))
    passed = sum(c["passed"] for c in checks)
    result = {"all_pass": passed == len(checks), "checks": checks,
              "summary": {"total": len(checks), "passed": passed, "failed": len(checks)-passed},
              "scope": "artifact and historical snapshot consistency only; no process attachment or fresh live read"}
    (OUT / "verify_result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result["all_pass"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
