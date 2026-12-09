#!/usr/bin/env python3
"""Read-only live verification for the documented player attribute layout.
Uses the existing t25_live_broker (PROCESS_VM_READ/query only) and repeats the
6,000-player distribution comparison. No process writes or code patching."""
import json, runpy
from pathlib import Path

ROOT = Path(r"<fm27game>/tracks/t32_goalkeeper_ai_engine")
OUT = ROOT / "out"
DLL = Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll")


def main():
    checks = []
    def add(name, passed, detail):
        checks.append({"name": name, "passed": bool(passed), "detail": detail})
    add("dll_present", DLL.is_file(), str(DLL))
    size = DLL.stat().st_size if DLL.is_file() else 0
    add("dll_size", size == 406938072, {"observed": size, "expected": 406938072})
    try:
        worker = runpy.run_path(str(ROOT / "work" / "validate_attr_map_live.py"))
        evidence = OUT / "live_attribute_sample.json"
        worker["main"](6000, str(evidence))
        d = json.loads(evidence.read_text(encoding="utf-8"))
        by_name = {x["attr"]: x for x in d["stats"]}
        expected = {"handling":"0x16a", "aerial_reach":"0x16b", "command_of_area":"0x16c",
                    "communication":"0x16d", "kicking":"0x16e", "throwing":"0x16f",
                    "one_on_ones":"0x172", "reflexes":"0x174", "eccentricity":"0x17e",
                    "rushing_out":"0x17f", "punching":"0x180"}
        offsets_ok = all(by_name.get(k, {}).get("off") == v for k, v in expected.items())
        add("live_attribute_offsets", offsets_ok, {k: by_name.get(k, {}).get("off") for k in expected})
        deltas_ok = all(by_name.get(k, {}).get("delta", -999) > 20 for k in expected)
        add("live_gk_enrichment", deltas_ok, {k: by_name.get(k, {}).get("delta") for k in expected})
        counts_ok = d["sampled"] > 0 and d["n_gk"] > 0 and d["n_field"] > 0
        add("live_sample_counts", counts_ok, {k:d[k] for k in ("sampled","n_gk","n_field")})
    except Exception as exc:
        add("live_attribute_probe", False, f"{type(exc).__name__}: {exc}")
    failed = sum(not c["passed"] for c in checks)
    result = {"all_pass": failed == 0, "checks": checks,
              "summary": {"total": len(checks), "passed": len(checks)-failed, "failed": failed}}
    (OUT / "verify_result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0 if result["all_pass"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
