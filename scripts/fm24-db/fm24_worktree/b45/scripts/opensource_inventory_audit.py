#!/usr/bin/env python3
"""Re-runnable audit of ``opensource/SCRIPTS_INVENTORY.md`` against ``scripts/``.

Checks, per script:

* **coverage** -- is the script named in the inventory at all?
* **help** -- does ``py -V:3.12 -I <script> --help`` exit 0?
* **old path** -- does the source hardcode the retired workspace root
  ``D:\\tmp\\fm24`` (the live one is ``<work-root>\\fm24``)?
* **absolute path** -- does it hardcode any absolute drive path?
* **third-party** -- zstandard / cryptography / numpy / pefile / capstone / PIL
* **data deps** -- which ``reports/`` subtrees it reads

Nothing is imported or executed beyond ``--help``; no file outside the workspace
is touched. Exit 0 when every packaging-designated script passes its checks,
1 when a packaging script has a hard defect, 2 on usage error.

This script only *reports*. It deliberately does not modify any script, because
several of them belong to other work channels (see the task book).
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
INVENTORY = ROOT / "opensource" / "SCRIPTS_INVENTORY.md"
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

THIRD_PARTY = ("zstandard", "cryptography", "numpy", "pefile", "capstone", "PIL", "requests")
# Scripts the inventory marks as "进包" / "条件进包" (must be clean to package).
PACKAGING: dict[str, str] = {
    "modding_read_fmf": "进包",
    "modding_editor_fmf_crypto": "进包",
    "modding_editor_fmf_write": "进包",
    "modding_decode_dbc": "进包",
    "modding_encode_dbc": "进包",
    "modding_editor_xml": "进包",
    "modding_read_dbdat": "进包",
    "modding_db_names": "进包",
    "modding_club_stadium": "进包（带条件）",
    "editor_data_common": "进包",
    "editor_validate": "进包（带条件）",
    "editor_diff": "进包",
    "editor_gen": "进包",
    "modding_merge_semantics": "进包",
    "editor_id_provider": "进包（候选）",
    "fmedit": "进包（候选）",
    "modding_editor_schema": "条件进包",
    "modding_editor_presets": "条件进包",
    "modding_decode_presets": "条件进包",
    "editor_preset_to_spec": "条件进包",
    "editor_property_map": "条件进包",
}

OLD_PATH = re.compile(r"[Dd]:[\\/]+tmp[\\/]+fm24(?!_worktree|2b)")
ABS_PATH = re.compile(r"[A-Za-z]:[\\/]{1,2}[^'\"\r\n]{3,80}")
# This audit's own source necessarily contains the patterns above as literals;
# exclude self-hits so they are not reported as defects of a script.
SELF_NAME = "opensource_inventory_audit.py"
IMPORT_RE = re.compile(r"^\s*(?:from|import)\s+([A-Za-z0-9_.]+)", re.M)

# A path literal quoted inside a documentation table is a *historical record* of a
# defect, not a live defect. Without this filter, a renderer that writes "old path
# D:\tmp\fm24 must be fixed" into markdown gets flagged as itself containing the
# retired path -- which is how `opensource_unlisted_section.py` was misreported.
#
# Such a line appears as a Python string literal holding a markdown row, e.g.
#     "| 4 | `fmedit` ... `D:\\tmp\\fm24` | §A | ... |",
# so it does not start with '|' in the source. Detect the *rendered row* shape
# instead: a line containing at least two '|' separators and a markdown code span.
DOC_ROW_HINT = re.compile(r"\|.*\|.*\|")


def _code_only(text: str) -> str:
    """Drop markdown table rows, which carry quoted historical paths, not code."""
    return "\n".join(
        line for line in text.splitlines()
        if not DOC_ROW_HINT.search(line)
    )


def classify(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8", errors="replace")
    imports = set(IMPORT_RE.findall(text))
    top = {name.split(".")[0] for name in imports}
    scan_text = _code_only(text)
    docs = ""
    if '"""' in text:
        docs = text.split('"""')[1].strip().splitlines()[0] if text.split('"""')[1].strip() else ""
    return {
        "name": path.name,
        "doc": docs[:120],
        "third_party": sorted(top & set(THIRD_PARTY)),
        "local_imports": sorted(n for n in top if (SCRIPTS / f"{n}.py").exists()),
        "old_path_hits": [] if path.name == SELF_NAME else OLD_PATH.findall(scan_text),
        "abs_paths": [] if path.name == SELF_NAME else sorted(
            {m.group(0) for m in ABS_PATH.finditer(scan_text)
             if any(k in m.group(0) for k in
                    ("tmp", "SteamLibrary", "Documents", "Sports Interactive"))}),
        "reports_deps": sorted(set(re.findall(r"reports/[a-zA-Z0-9_]+", text))),
        # IDA detection: an actual import of an IDA module, not merely the word
        # appearing in a string/comparison inside some other script.
        "ida": bool({"ida", "idaapi", "idalib", "ida_idaapi", "ida_funcs",
                     "ida_bytes", "ida_name", "idapro", "ida_auto", "ida_hexrays",
                     "ida_ua", "idautils", "idc"} & top),
    }


def help_ok(name: str) -> tuple[bool, str]:
    try:
        result = subprocess.run([sys.executable, "-I", str(SCRIPTS / f"{name}.py"), "--help"],
                                capture_output=True, timeout=120,
                                encoding="utf-8", errors="replace")
    except subprocess.TimeoutExpired:
        return False, "timeout"
    if result.returncode != 0:
        tail = (result.stderr or "").strip().splitlines()
        return False, f"rc={result.returncode} {tail[-1][:90] if tail else ''}"
    return True, ""


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Audit opensource/SCRIPTS_INVENTORY.md against scripts/ (read-only)")
    parser.add_argument("--output", type=Path,
                        default=ROOT / "reports" / "editor_gen" / "opensource_inventory_audit.json")
    parser.add_argument("--no-help", action="store_true",
                        help="skip the per-script --help subprocess check (faster)")
    args = parser.parse_args()

    inventory_text = INVENTORY.read_text(encoding="utf-8")
    listed = set(re.findall(r"`([A-Za-z0-9_]+\.py)`", inventory_text))
    actual = sorted(p.name for p in SCRIPTS.glob("*.py"))

    rows: list[dict[str, Any]] = []
    for name in actual:
        info = classify(SCRIPTS / name)
        stem = name[:-3]
        info["in_inventory"] = name in listed
        info["packaging_decision"] = PACKAGING.get(stem)
        if info["packaging_decision"] and not args.no_help:
            ok, note = help_ok(stem)
            info["help_ok"], info["help_note"] = ok, note
        rows.append(info)

    unlisted = [r["name"] for r in rows if not r["in_inventory"]]
    listed_missing = sorted(listed - set(actual))
    packaging = [r for r in rows if r["packaging_decision"]]
    help_failures = [r["name"] for r in packaging if r.get("help_ok") is False]
    old_path = [r["name"] for r in rows if r["old_path_hits"]]
    abs_path = [r["name"] for r in rows if r["abs_paths"]]
    # local imports that are themselves not in the inventory cascade into the package
    cascade: dict[str, list[str]] = {}
    for row in packaging:
        extra = [n for n in row["local_imports"] if f"{n}.py" not in listed]
        if extra:
            cascade[row["name"]] = extra
    no_help_attr = []
    for row in packaging:
        text = (SCRIPTS / row["name"]).read_text(encoding="utf-8", errors="replace")
        if "argparse" not in text and "__main__" in text:
            no_help_attr.append(row["name"])

    report = {
        "tool": "opensource_inventory_audit.py",
        "inventory": str(INVENTORY.relative_to(ROOT)),
        "counts": {
            "scripts_on_disk": len(actual),
            "names_in_inventory": len(listed),
            "unlisted_in_disk": len(unlisted),
            "listed_but_absent": len(listed_missing),
            "packaging_designated": len(packaging),
        },
        "defects": {
            "unlisted_scripts": unlisted,
            "listed_but_absent": listed_missing,
            "packaging_help_failures": help_failures,
            "scripts_with_retired_root_path": old_path,
            "scripts_with_absolute_drive_path": abs_path,
            "packaging_local_imports_not_in_inventory": cascade,
        },
        "packaging_dependency_matrix": {
            r["name"]: {
                "decision": r["packaging_decision"],
                "third_party": r["third_party"],
                "local_imports": r["local_imports"],
                "reports_deps": r["reports_deps"],
                "help_ok": r.get("help_ok"),
            }
            for r in packaging
        },
        "all_scripts": rows,
    }
    out = args.output if args.output.is_absolute() else ROOT / args.output
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"scripts on disk      : {len(actual)}")
    print(f"names in inventory   : {len(listed)}")
    print(f"UNLISTED in inventory: {len(unlisted)}")
    print(f"listed but absent    : {len(listed_missing)}")
    print(f"packaging designated : {len(packaging)}")
    print(f"  help failures      : {len(help_failures)} {help_failures}")
    print(f"  retired-root paths : {len(old_path)} {old_path}")
    print(f"  absolute-drive paths: {len(abs_path)} {abs_path}")
    print(f"  import cascade gaps : {len(cascade)} {list(cascade)}")
    print("wrote", out)
    hard_defect = help_failures or old_path
    return 1 if hard_defect else 0


if __name__ == "__main__":
    raise SystemExit(main())
