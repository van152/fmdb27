#!/usr/bin/env python3
"""Audit all 14 Wave 4 track deliverables and extract key verified metrics."""
from __future__ import annotations

import json
import pathlib
import os

ROOT = pathlib.Path(os.environ.get("FM_DYNAMIC_ROOT", ".") + "/" + "wave4")
OUT = pathlib.Path(os.environ.get("FM_DYNAMIC_ROOT", ".") + "/" + "wave4_audit.json")


def main():
    audit = {}
    for d in sorted(ROOT.iterdir()):
        if not d.is_dir():
            continue
        rep = d / "REPORT.md"
        ver = d / "verification.json"
        pys = list(d.rglob("*.py"))
        py_lines = sum(len(p.read_text(encoding="utf-8", errors="ignore").splitlines()) for p in pys)
        vdata = None
        if ver.exists():
            try:
                vdata = json.loads(ver.read_text(encoding="utf-8"))
            except Exception as e:
                vdata = {"parse_error": str(e)}
        pass_val = None
        if isinstance(vdata, dict):
            for k in ("all_pass", "passed", "status", "ok"):
                if k in vdata:
                    pass_val = vdata[k]
                    break
        rep_bytes = rep.stat().st_size if rep.exists() else 0
        audit[d.name] = {
            "report_bytes": rep_bytes,
            "py_files": len(pys),
            "py_lines": py_lines,
            "pass_val": pass_val,
            "ver_size": ver.stat().st_size if ver.exists() else 0,
        }
        print(f"{d.name:<54} REP={rep_bytes:6d}B  PY={py_lines:4d}L ({len(pys)}f)  PASS={str(pass_val):<10}")
    OUT.write_text(json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
