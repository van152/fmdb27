#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T21D repository-level consistency audit; no game data is opened."""
from __future__ import annotations

import argparse
import importlib.util
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def selftest() -> None:
    master = ROOT / "reports" / "FM27_GAME_MASTER_REPORT.md"
    master_text = master.read_text(encoding="utf-8")
    assert "294.5 MB 加密" not in master_text, "master report still contains the rejected claim"

    tracks_index = ROOT / "tracks" / "README.md"
    index_text = tracks_index.read_text(encoding="utf-8")
    rows = []
    for line in index_text.splitlines():
        if not line.startswith("|") or "`" not in line:
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) < 6 or cells[0] in {"轨道号", "---"}:
            continue
        directory = cells[1].strip("`")
        if directory.startswith("tracks/"):
            directory = directory[len("tracks/"):]
        path = ROOT / "tracks" / directory
        assert path.is_dir(), f"track directory listed but absent: {directory}"
        report_link = re.search(r"\]\(([^)]+)\)", cells[4])
        assert report_link, f"missing report link in row: {line}"
        report_path = tracks_index.parent / report_link.group(1)
        assert report_path.is_file(), f"report linked but absent: {report_path}"
        rows.append(directory)
    assert len(rows) >= 21, f"tracks README has only {len(rows)} track rows"

    runner_path = ROOT / "scripts" / "run_all_selftests.py"
    spec = importlib.util.spec_from_file_location("fm27_run_all_selftests", runner_path)
    assert spec is not None and spec.loader is not None
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    selected = runner.get_verify_scripts()
    assert "t21_plugin_internals.py" in selected
    assert "t21d_repo_audit.py" in selected
    for pattern in ("t21a_*.py", "t21b_*.py", "t21c_*.py"):
        for script in (ROOT / "scripts").glob(pattern):
            if script.exists():
                assert script.name in selected, f"existing follow-on T21 script omitted: {script.name}"
    missing = [name for name in selected if not (ROOT / "scripts" / name).exists()]
    assert not missing, f"runner selected missing scripts: {missing}"

    root_readme = ROOT / "README.md"
    readme_text = root_readme.read_text(encoding="utf-8")
    assert "scripts\\run_all_selftests.py" in readme_text or "scripts/run_all_selftests.py" in readme_text

    print(f"PASS: master report corrected; tracks indexed={len(rows)}; runner scripts={len(selected)}; root README command present")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args()
    if not args.selftest:
        parser.error("use --selftest")
    selftest()
    return 0


if __name__ == "__main__":
    sys.exit(main())
