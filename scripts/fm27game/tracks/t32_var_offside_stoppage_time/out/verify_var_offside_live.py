#!/usr/bin/env python3
"""Read-only static + live verification for T32 FM27 findings.

No process writes, debug attach, breakpoints, or thread control. The report is
intentionally fail-closed on the unclosed VAR/offside/penalty core.
"""
from __future__ import annotations
import json, struct, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
DLL = Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll")
PID = 29412

def check(name, passed, **detail):
    return {"name": name, "pass": bool(passed), **detail}

def read_live(rva: str, size: int = 8):
    p = subprocess.run([sys.executable, str(ROOT / "scripts/t25_live_broker.py"), "--pid", str(PID),
                        "read-rva", rva, str(size)], capture_output=True, text=True, timeout=60)
    if p.returncode:
        raise RuntimeError((p.stderr or p.stdout).strip())
    return json.loads(p.stdout)

def main():
    checks = []
    try:
        sys.path.insert(0, str(ROOT / "scripts"))
        from t25_re_toolkit import PluginToolkit
        tk = PluginToolkit(DLL)
        checks.append(check("target_dll_exists", DLL.exists(), path=str(DLL)))
        checks.append(check("pe_image_size", tk.size_of_image == 0x1849A000,
                           observed=hex(tk.size_of_image), expected="0x1849a000"))
        # Function-boundary checks from PE exception/pdata table.
        expected = {
            "var_rule_match": (0x12FB6C0, 0x12FBF87),
            "var_rule_fallback": (0x12FC290, 0x12FC5A6),
            "offside_rule_reader": (0x1B70CF0, 0x1B70E08),
            "stats_serializer": (0x381AA70, 0x381E474),
            "match_builder": (0x452BBA0, 0x452C65F),
            "stoppage_accumulator_worker": (0x47C5350, 0x47C58BF),
            "added_time_calculator": (0x945C0, 0x96256),
        }
        for name, (beg, end) in expected.items():
            got = tk.find_func(beg)
            checks.append(check("pdata_" + name, got == (beg, end),
                                expected=[hex(beg), hex(end)],
                                observed=[hex(x) for x in got] if got else None))
        # Raw instruction fingerprints (RVA bytes) pin the formula access sites.
        fingerprints = {
            "stoppage_formula_start": (0x381AF24, bytes.fromhex("f3410f2ab6ec54")),
            "out_of_play_accumulator_load": (0x381B3FA, bytes.fromhex("418b87ec540100")),
            "offside_law_word_load": (0x381D9B1, bytes.fromhex("410fb785d00a0000")),
            "penalty_counter_byte_load": (0x381C408, bytes.fromhex("0fb6b763010000")),
            "distance_fragment_accumulator_load": (0x94F8E, bytes.fromhex("8b86ec540100")),
        }
        for name, (rva, pattern) in fingerprints.items():
            observed = tk.read_rva(rva, len(pattern))
            checks.append(check("fingerprint_" + name, observed == pattern,
                                rva=hex(rva), expected=pattern.hex(), observed=observed.hex()))
        constants = [(0x4CA58E0, "<f", 0.25), (0x4C5ED00, "<f", 60.0),
                     (0x4DFD150, "<f", -90.0), (0x4CBDC9C, "<f", -30.0),
                     (0x4DFD148, "<d", 60.0), (0x4C58A78, "<f", 100.0),
                     (0x4C5D3D8, "<f", 0.2)]
        for rva, fmt, want in constants:
            got = struct.unpack(fmt, tk.read_rva(rva, struct.calcsize(fmt)))[0]
            checks.append(check("constant_" + hex(rva), abs(got - want) < 1e-6,
                                rva=hex(rva), expected=want, observed=got))
        tk.close()
    except Exception as e:
        checks.append(check("static_analysis_completed", False, error=repr(e)))

    # Read-only runtime checks against the running FM process.
    try:
        live = read_live("0x586FB10", 16)
        ptrs = bytes.fromhex(live["hex"])
        p0, p1 = struct.unpack("<QQ", ptrs)
        checks.append(check("live_pid_module", live.get("pid") == PID and int(live["module_base"], 16) > 0,
                            pid=live.get("pid"), module_base=live.get("module_base")))
        checks.append(check("live_global_586fb10_nonnull", p0 != 0 and p1 != 0,
                            global_rva="0x586fb10", first=hex(p0), second=hex(p1)))
        checks.append(check("live_global_read_size", live.get("size") == 16,
                            observed=live.get("size"), expected=16))
    except Exception as e:
        checks.append(check("live_read_only_probe", False, error=repr(e)))

    # These are evidence limits, not technical assertions. They keep a green
    # static snapshot from being mislabeled as a recovered/validated referee AI.
    checks.extend([
        check("var_core_decision_formula", False, status="NOT_ESTABLISHED",
              reason="rule matcher/configuration paths are located; trigger/confidence/overturn logic is not closed"),
        check("offside_geometry_and_tolerance", False, status="NOT_ESTABLISHED",
              reason="daylight rule read and law selector found; geometry/error formula not recovered"),
        check("penalty_decision_probability", False, status="NOT_ESTABLISHED",
              reason="stats byte and attribute labels found; foul/taker/keeper probabilities not recovered"),
        check("all_accumulator_increment_semantics", False, status="PARTIAL",
              reason="four direct increment sites found, semantic mapping not closed"),
    ])
    passed = sum(c["pass"] for c in checks)
    result = {"track": "T32-06", "build": "FM27 Steam 26797085", "pid_requested": PID,
              "analysis_mode": "read-only static PE/disassembly + read-only broker",
              "all_pass": passed == len(checks), "checks": checks,
              "summary": {"total": len(checks), "passed": passed, "failed": len(checks)-passed,
                          "evidence_complete_for_claimed_core": False}}
    (OUT / "verify_result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0 if result["all_pass"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
