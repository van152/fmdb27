#!/usr/bin/env python3
"""Run all final FM27 static reverse-engineering track selftests."""
from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = ROOT / "scripts"

BASE_VERIFY_SCRIPTS = [
    "t01_jsb_verify.py",
    "t02_verify.py",
    "t02b_tac_verify.py",
    "t03_verify.py",
    "t04_verify.py",
    "t05_verify.py",
    "t06_verify.py",
    "t07_verify.py",
    "t08_verify.py",
    "t09_verify.py",
    "t10_verify.py",
    "t11_verify.py",
    "t12_verify.py",
    "t13_verify.py",
    "t14_verify.py",
    "t15_verify.py",
    "t16_verify.py",
    "t17_verify.py",
    "t18_verify.py",
    "t19_verify.py",
    "t20_verify.py",
]


def get_verify_scripts() -> list[str]:
    """Use the final manifest so a missing script cannot silently shrink coverage."""
    return [*BASE_VERIFY_SCRIPTS,
            "t21_plugin_internals.py", "t21a_attr_gap.py", "t21b_training_growth.py",
            "t21c_ca_pa.py", "t21d_repo_audit.py"]


def main() -> int:
    verify_scripts = get_verify_scripts()
    passed = 0
    failed: list[tuple[str, int]] = []
    t_all = time.perf_counter()

    for name in verify_scripts:
        script_path = SCRIPTS_DIR / name
        if not script_path.exists():
            print(f"[MISS] {name}")
            failed.append((name, -1))
            continue
        t0 = time.perf_counter()
        proc = subprocess.run(
            ["py", "-V:3.12", "-B", str(script_path), "--selftest"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        dt = time.perf_counter() - t0
        if proc.returncode == 0:
            passed += 1
            print(f"[PASS] {name:22s} ({dt:6.2f}s)")
        else:
            failed.append((name, proc.returncode))
            print(f"[FAIL] {name:22s} RC={proc.returncode} ({dt:6.2f}s)")
            tail = (proc.stderr or proc.stdout or "").strip().splitlines()[-3:]
            for line in tail:
                print(f"       {line}")

    total_dt = time.perf_counter() - t_all
    print(f"\nSUMMARY: {passed}/{len(verify_scripts)} PASS in {total_dt:.2f}s")
    if failed:
        print("FAILED:", failed)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
