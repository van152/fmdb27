#!/usr/bin/env python3
"""Recreate full local schema reports from the bundled metadata modules.

Only metadata is reconstructed.  Use --output to select a writable directory;
the default is .work/rebuilt, never the source game or input database folders.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = ROOT / "schemas"


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_report(name: str, schemas_dir: Path = SCHEMAS) -> dict:
    """Load one split report, checking that every manifest part is present."""
    module = Path(schemas_dir) / name
    manifest = load_json(module / "manifest.json")
    report = dict(manifest.get("metadata", {}))
    for part in manifest.get("metadata_parts", []):
        value = load_json(module / part["file"])
        if part.get("array_chunk") is not None:
            report.setdefault(part["key"], []).extend(value)
        else:
            report[part["key"]] = value
    table_kind = manifest["table_kind"]
    if table_kind == "none":
        return report
    tables = [] if table_kind == "array" else {}
    for part in manifest["parts"]:
        value = load_json(module / part["file"])
        if table_kind == "array":
            tables.append(value)
        else:
            tables[part["key"]] = value
    report["tables"] = tables
    return report


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                    encoding="utf-8", newline="\n")


def rebuild(output_dir: Path, schemas_dir: Path = SCHEMAS) -> list[Path]:
    output_dir = output_dir.expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for manifest_path in sorted(schemas_dir.glob("*/manifest.json")):
        manifest = load_json(manifest_path)
        target = output_dir / manifest["output_name"]
        write_json(target, load_report(manifest_path.parent.name, schemas_dir))
        written.append(target)
    return written


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / ".work" / "rebuilt",
                        help="output directory (default: .work/rebuilt)")
    parser.add_argument("--list", action="store_true", help="list available reports")
    args = parser.parse_args(argv)
    if args.list:
        for path in sorted(SCHEMAS.glob("*/manifest.json")):
            manifest = load_json(path)
            print(f"{path.parent.name} -> {manifest['output_name']}")
        return 0
    try:
        written = rebuild(args.output)
    except (OSError, KeyError, json.JSONDecodeError) as exc:
        parser.exit(2, f"Cannot rebuild schemas: {exc}\n")
    for path in written:
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
