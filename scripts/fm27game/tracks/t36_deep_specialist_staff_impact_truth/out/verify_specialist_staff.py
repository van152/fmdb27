#!/usr/bin/env python3
"""Reproducible static/source-model checks; does not attach to or read fm.exe."""
from __future__ import annotations
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from scripts.t25_re_toolkit import PluginToolkit  # noqa: E402
from reimpl_specialist_staff_impact import CATEGORY_BASES, StarThreshold, coach_base_score, lookup_stars  # noqa: E402

checks = []
def check(name, ok, detail):
    checks.append({"name": name, "passed": bool(ok), "detail": detail})

try:
    tk = PluginToolkit()
    try:
        f1 = tk.find_func(0x03E6C070)
        f2 = tk.find_func(0x00B37740)
        dis = tk.disasm(0x03E6C070, 300)
        check("coach_formatter_pdata", f1 == (0x03E6C070, 0x03E6C51B), str(f1))
        check("threshold_helper_pdata", f2 is not None and f2[0] == 0x00B37740, str(f2))
        check("nine_way_category_dispatch", "0x0512BD9C" in dis and "cmp        rcx, 8" in dis, "disassembly references the documented jump table and selector bound")
        check("category_base_immediates", all(f"0x{v:x}" in dis.lower() for v in CATEGORY_BASES.values()), "all 9 category bases found in targeted function disassembly")
        check("threshold_helper_call", "0x00B37740" in dis, "coach formatter calls threshold lookup at 0x00B37740")
    finally:
        tk.close()
except Exception as e:
    check("static_binary_access", False, f"{type(e).__name__}: {e}")

check("python_base_cases", [coach_base_score(k) for k in range(9)] == list(CATEGORY_BASES.values()), "9 category base outputs")
check("python_penalty_bounds", coach_base_score(0, 3) == 3000 and coach_base_score(8, 3) == 3300, "documented sentinel penalty endpoints")
check("python_threshold_lookup", lookup_stars(15, [StarThreshold(10, 1), StarThreshold(20, 2)]) == 1 and lookup_stars(9, [StarThreshold(10, 1)]) is None, "ascending threshold binary lookup semantics")

result = {
    "all_pass": all(c["passed"] for c in checks),
    "checks": checks,
    "summary": {
        "mode": "static binary + model unit checks; no live game process access",
        "passed": sum(c["passed"] for c in checks),
        "total": len(checks),
        "does_not_validate": ["real-time staff effects", "runtime heap thresholds", "live save-wide behavior", "non-coach staff formulas"]
    }
}
(HERE / "verify_result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
print(json.dumps(result, indent=2))
sys.exit(0 if result["all_pass"] else 1)
