#!/usr/bin/env python3
"""Audit all Wave 5 tracks and auto-promote out/verification.json if needed."""
from __future__ import annotations

import json
import pathlib
import os


def main() -> None:
    root = pathlib.Path(os.environ.get("FM_DYNAMIC_ROOT", ".") + "/" + "wave5")
    rows = []
    for d in sorted(p for p in root.iterdir() if p.is_dir()):
        rep = d / "REPORT.md"
        ver = d / "verification.json"
        if not ver.exists() and (d / "out" / "verification.json").exists():
            ver.write_bytes((d / "out" / "verification.json").read_bytes())
        pys = list(d.glob("*.py"))
        py_lines = sum(len(p.read_text(encoding="utf-8", errors="ignore").splitlines()) for p in pys)
        rep_kb = round(rep.stat().st_size / 1024, 1) if rep.exists() else 0.0
        a_ok = v_ok = e_ok = None
        if ver.exists():
            try:
                j = json.loads(ver.read_text(encoding="utf-8"))
                a_ok = j.get("artifact_verification_pass")
                v_ok = j.get("all_pass")
                e_ok = j.get("exact_engine_closed")
            except Exception as ex:
                v_ok = f"ERR:{ex}"
        rows.append((d.name, rep_kb, ver.exists(), len(pys), py_lines, a_ok, v_ok, e_ok))

    print(f"Total Wave 5 tracks: {len(rows)}")
    print(f"{'Track':56s} {'RepKB':>6s} {'Ver':>5s} {'Py':>3s} {'Lines':>6s} {'ArtOK':>6s} {'AllOK':>6s} {'Closed':>6s}")
    for r in rows:
        print(f"{r[0]:56s} {r[1]:6.1f} {str(r[2]):>5s} {r[3]:3d} {r[4]:6d} {str(r[5]):>6s} {str(r[6]):>6s} {str(r[7]):>6s}")
    tot_kb = sum(r[1] for r in rows)
    tot_py = sum(r[3] for r in rows)
    tot_ln = sum(r[4] for r in rows)
    missing = [r[0] for r in rows if r[1] == 0 or not r[2]]
    print(f"TOTAL: {len(rows)} tracks | {tot_kb:.1f} KB reports | {tot_py} .py / {tot_ln} lines | missing={len(missing)} {missing}")


if __name__ == "__main__":
    main()
