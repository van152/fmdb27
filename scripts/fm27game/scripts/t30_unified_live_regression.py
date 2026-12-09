#!/usr/bin/env python3
"""Read-only T25–T29 output inventory and verification-status aggregator."""
from __future__ import annotations
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TRACKS_DIR = ROOT / "tracks"
OUT_JSON = ROOT / "reports" / "T25_T29_UNIFIED_REGRESSION_AUDIT.json"


def _truth(value):
    if isinstance(value, bool): return value
    if isinstance(value, (int, float)): return value != 0
    if isinstance(value, str):
        v = value.strip().upper()
        if v in {"PASS", "PASSED", "OK", "TRUE", "SUCCESS"}: return True
        if v in {"FAIL", "FAILED", "FALSE", "ERROR"}: return False
    return None


def infer_status(data):
    """Recognize legacy and current verifier schemas without treating warnings as passes."""
    if not isinstance(data, dict): return None
    for key in ("all_pass", "overall_ok", "all_checks_passed", "overall_pass", "all_assertions_passed"):
        if key in data:
            val = _truth(data[key])
            if val is not None: return val
    for key in ("result", "overall", "status"):
        val = _truth(data.get(key))
        if val is not None: return val
    summary = data.get("summary")
    if isinstance(summary, dict):
        for key in ("overall_ok", "all_pass", "all_checks_passed", "overall_pass", "all_assertions_passed"):
            val = _truth(summary.get(key))
            if val is not None: return val
        # result is a common source format (e.g. summary.result == PASS)
        val = _truth(summary.get("result"))
        if val is not None: return val
        if "failed" in summary:
            try: return int(summary["failed"]) == 0
            except (TypeError, ValueError): pass
        if "fail" in summary:
            try: return int(summary["fail"]) == 0
            except (TypeError, ValueError): pass
        if "total" in summary and ("passed" in summary or "pass" in summary):
            try:
                total = int(summary["total"])
                passed = int(summary.get("passed", summary.get("pass", 0)))
                failed = int(summary.get("failed", summary.get("fail", total-passed)))
                return total > 0 and failed == 0 and passed == total
            except (TypeError, ValueError): pass
    checks = data.get("checks", data.get("assertions"))
    if isinstance(checks, list) and checks:
        states = []
        for item in checks:
            if not isinstance(item, dict): continue
            state = _truth(item.get("status"))
            if state is None:
                for key in ("passed", "pass", "ok"):
                    if key in item:
                        state = _truth(item[key]); break
            if state is not None: states.append(state)
        return all(states) if states else None
    # Track-specific pool list schema
    pools = data.get("pools")
    if isinstance(pools, list) and pools:
        states = [p.get("pass") for p in pools if isinstance(p, dict) and isinstance(p.get("pass"), bool)]
        return all(states) if len(states) == len(pools) else None
    return None


def inspect_track(track_dir: Path) -> dict:
    out_dir = track_dir / "out"
    files = sorted(p for p in out_dir.glob("*") if p.is_file()) if out_dir.exists() else []
    names = [p.name for p in files]
    verify_json = out_dir / "verify_result.json"
    data = None; verify_summary = None; verify_pass = None
    if verify_json.exists():
        try:
            data = json.loads(verify_json.read_text(encoding="utf-8", errors="replace"))
            verify_pass = infer_status(data)
            verify_summary = {"size_bytes": verify_json.stat().st_size,
                              "top_keys": list(data)[:10] if isinstance(data, dict) else [type(data).__name__],
                              "inferred_pass": verify_pass}
        except Exception as exc:
            verify_summary = {"error": str(exc)}
    scripts = [p for p in files if p.name.startswith("verify_") and p.suffix == ".py"]
    if not scripts: scripts = list(track_dir.glob("verify_*.py"))
    return {"track": track_dir.name, "wave": track_dir.name.split("_")[0].upper(),
            "file_count": len(files), "total_bytes": sum(p.stat().st_size for p in files),
            "has_report": "REPORT.md" in names, "has_done": "DONE.md" in names,
            "has_verify_script": bool(scripts),
            "verify_script": str(scripts[0].relative_to(ROOT)) if scripts else None,
            "has_verify_result": verify_json.exists(), "verify_pass": verify_pass,
            "verify_summary": verify_summary, "files": names}


def main():
    started = time.time()
    dirs = sorted(d for d in TRACKS_DIR.iterdir() if d.is_dir() and d.name.startswith(("t25_", "t26_", "t27_", "t28_", "t29_")))
    # Do not silently claim a live attach if run outside Windows. Broker call is read-only.
    broker = {"attempted": False, "mode": "not_attempted"}
    if os.name == "nt":
        broker["attempted"] = True
        try:
            cmd = ["py", "-V:3.12", "-B", str(ROOT / "scripts" / "t25_live_broker.py"), "read-rva", "0x58268E0", "4", "--pid", "29412"]
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
            broker.update(returncode=proc.returncode, stdout=proc.stdout.strip()[:300], stderr=proc.stderr.strip()[:200], mode="read_only_probe")
        except Exception as exc: broker.update(mode="read_only_probe_error", error=str(exc))
    else:
        broker["note"] = "Live Windows process memory is unavailable from this host; no live verification claimed."
    results = [inspect_track(d) for d in dirs]
    by_wave = {}
    for r in results: by_wave.setdefault(r["wave"], []).append(r)
    report = {"generated_at": time.strftime("%Y-%m-%d %H:%M:%S"), "elapsed_sec": round(time.time()-started, 2),
              "live_broker_date_check": broker,
              "totals": {"total_tracks": len(results), "with_report": sum(r["has_report"] for r in results),
                         "with_done": sum(r["has_done"] for r in results), "with_verify_script": sum(r["has_verify_script"] for r in results),
                         "with_verify_result": sum(r["has_verify_result"] for r in results),
                         "inferred_pass": sum(r["verify_pass"] is True for r in results),
                         "inferred_fail": sum(r["verify_pass"] is False for r in results),
                         "inferred_unknown": sum(r["verify_pass"] is None for r in results),
                         "total_output_files": sum(r["file_count"] for r in results),
                         "total_output_mb": round(sum(r["total_bytes"] for r in results)/(1024*1024), 2)},
              "wave_counts": {w: len(v) for w,v in sorted(by_wave.items())}, "tracks": results}
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report["totals"], indent=2)); print("Wave counts:", report["wave_counts"])
    for r in results:
        flag = "PASS" if r["verify_pass"] is True else "FAIL" if r["verify_pass"] is False else "UNK "
        print(f"[{flag}] {r['track']:46s} files={r['file_count']:2d} rep={int(r['has_report'])} done={int(r['has_done'])} vr={int(r['has_verify_result'])}")

if __name__ == "__main__": main()
