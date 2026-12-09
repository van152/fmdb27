#!/usr/bin/env python3
"""Local consistency checks only; deliberately not a live/gameplay validator."""
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
import reimpl_teamtalk_interaction as engine

checks = []
def check(name, ok, detail):
    checks.append({"name": name, "pass": bool(ok), "detail": detail})

try:
    m = json.loads((HERE / "interaction_matrix.json").read_text(encoding="utf-8"))
    check("matrix_json_valid", True, f"status={m['status']}")
except Exception as e:
    m = {}
    check("matrix_json_valid", False, repr(e))

check("build_and_known_rvas", engine.BUILD == 26797085 and engine.KNOWN_RVAS["morale_manager"] == 0x2511CF0,
      "build 26797085; MORALE_MANAGER RVA 0x2511CF0")
check("packed_date_decode", engine.decode_date(0x07EB0131) == engine.Date(2027, 305),
      str(engine.decode_date(0x07EB0131)))
check("teamtalk_date_gate", engine.teamtalk_schedule_gate(2027, 305) is False,
      "verified date-gate translation returns false for live example 2027-d305")
check("observed_selector_bitmap", [i for i in range(21) if engine.selector_kind_is_tested(i)] == [4, 5, 6, 7, 8, 20],
      "bitmap 0x1001F0 selects numeric kinds 4-8 and 20; semantic labels unresolved")
for f in ("vtable_team_talk_manager.json", "vtable_press_conference_manager.json",
          "vtable_media_manager.json", "disasm_teamtalk_2b58450.txt",
          "disasm_pressconf_2956500.txt", "disasm_morale_2511cf0_full.txt",
          "disasm_media_2131cc0_full.txt", "disasm_sub_11c7c40.txt"): 
    check("tool_output_" + f, (HERE / f).is_file() and (HERE / f).stat().st_size > 0,
          "t25_re_toolkit.py output present")
unknowns = m.get("unresolved_matrix_axes", {})
check("unknown_deltas_not_invented", bool(unknowns) and all(v is None for v in unknowns.values()),
      f"{sum(v is None for v in unknowns.values())}/{len(unknowns)} requested matrix axes null")
try:
    engine.resolve_player_reaction()
    fail_closed = False
except engine.UnsupportedExactModel:
    fail_closed = True
check("player_model_fails_closed", fail_closed, "raises UnsupportedExactModel rather than emit fabricated deltas")

# Existing reports document prior validation, not a fresh T36 live run.
src = ROOT / "tracks/t27_press_teamtalk_shouts_media/out/verify_result.json"
check("prior_evidence_present", src.is_file(), str(src))
# Deliverable completion is intentionally false: core reaction formula and matrix unresolved.
all_pass = all(c["pass"] for c in checks) and False
result = {
    "all_pass": all_pass,
    "checks": checks,
    "summary": {
        "local_checks_passed": sum(c["pass"] for c in checks),
        "local_checks_total": len(checks),
        "exact_engine_verified": False,
        "reason": "Reaction coefficients, option mappings, personality/score/context thresholds and outcome deltas remain unresolved; prior live checks do not validate this engine."
    }
}
(HERE / "verify_result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print(json.dumps(result, indent=2, ensure_ascii=False))
