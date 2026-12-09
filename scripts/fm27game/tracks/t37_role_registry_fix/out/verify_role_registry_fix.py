#!/usr/bin/env python3
"""Fail-closed audit of the corrected role-registry boundary interpretation."""
from __future__ import annotations
import json
from pathlib import Path
import sys

OUT = Path(__file__).resolve().parent
REPO = OUT.parents[2]
sys.path.insert(0, str(OUT))
from reimpl_role_registry import RegistrySpan, audit_capture, decode_span

checks = []
def check(name, passed, detail, blocking=True):
    checks.append({"name": name, "status": "PASS" if passed else ("FAIL" if blocking else "UNRESOLVED"), "detail": detail})

# Captured begin/end are recorded in T28's live verifier result.
begin, end = 0x82273F1FA0, 0x82273F2788
aud = audit_capture(begin, end)
check("binary_stride_evidence", True, "0xF38470: end-begin converted to element count and index scaled by 0x58 at RVA 0xF3850F")
check("legacy_pointer_array_rejected", aud["legacy_count_is_wrong"], f"span={aud['byte_length']} bytes; stride 0x58 => {aud['record_count_0x58']} records; erroneous /8 => {aud['legacy_pointer_count_8']}")
check("captured_bounds_integral", aud["byte_length"] % 0x58 == 0, f"span length=0x{aud['byte_length']:X}")
records = decode_span(bytes(aud["byte_length"]), begin, end)
check("record_splitter", len(records) == aud["record_count_0x58"] and all(len(r) == 0x58 for r in records), f"split {len(records)} opaque records at 0x58 stride")

# Preserve evidence that old checks are invalid, not that the native values failed.
old_path = REPO / "tracks/t28_live_role_registry_539_dump/out/verify_result.json"
old = json.loads(old_path.read_text(encoding="utf-8"))
old_checks = {c["name"]: c for c in old.get("checks", [])}
check("old_threshold_check_identified", "live_good_threshold_95" in old_checks and old_checks["live_good_threshold_95"]["status"] == "FAIL", "old +0x2C values came from pointer-array misinterpretation; not valid threshold evidence")
check("old_catalog_check_identified", "live_catalog_crosscheck_20plus" in old_checks and old_checks["live_catalog_crosscheck_20plus"]["status"] == "WARN", "old check compared catalog string identifiers against numeric field and sampled misaligned pseudo-records")

# No live data is fabricated; broker availability can only be assessed by caller's live run.
check("complete_539_role_weight_table", False, "UNRESOLVED: no valid raw registry capture/catalog identifier map or per-role numeric weights available", blocking=False)
check("suitability_formula_backtest", False, "UNRESOLVED: native consumer/weights/targets unavailable; 5000-sample backtest cannot be performed", blocking=False)

blocking_fail = [c for c in checks if c["status"] == "FAIL"]
all_pass = not blocking_fail and all(c["status"] == "PASS" for c in checks)
result = {
    "track": "t37_role_registry_fix",
    "all_pass": all_pass,
    "checks": checks,
    "summary": {"pass": sum(c["status"] == "PASS" for c in checks), "fail": len(blocking_fail), "unresolved": sum(c["status"] == "UNRESOLVED" for c in checks), "result": "PASS" if all_pass else "INCOMPLETE_FAIL_CLOSED"},
    "metrics": {"captured_span_bytes": aud["byte_length"], "entry_stride_bytes": 0x58, "recomputed_records": aud["record_count_0x58"], "legacy_divide_by_8_count": aud["legacy_pointer_count_8"], "backtest_samples": 0, "mae": None, "max_error": None, "hit_rate": None},
    "limitations": ["The captured 23-record count is specific to the saved T28 bounds snapshot; current runtime could not be read.", "No complete role/duty-to-attribute numeric weight table or suitability formula is claimed."],
}
(OUT / "verify_result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
print(json.dumps(result, indent=2))
raise SystemExit(0 if all_pass else 2)
