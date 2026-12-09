"""Read-only inventory of the special-folder resource roots declared by
`special folders.xml` (Editor + FM24 installation).

Nothing outside the workspace is written; the game/Documents trees are opened
read-only. Output: JSON inventory for `reports/editor_gen/EDITOR_RESOURCES_FULL.md`.

    python -I scripts/editor_resource_roots.py
    python -I scripts/editor_resource_roots.py --json out.json
"""
import argparse
import hashlib
import json
import struct
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EDITOR_DIR = Path(r"<steam-lib>/steamapps/common/Football Manager 2024 Editor")
XML_PATH = EDITOR_DIR / "special folders.xml"

# editor.exe special-folder registration evidence (static, L3).
# slot  = .sbss slot written by the registrar
# site  = call site of 0x14080d0e0 (2-arg) / 0x14080d1a0 (4-arg)
REG = {
    "app_data_folder": ("0x141b597f0", "0x1407df65b", "reg2"),
    "app_media_folder": ("0x141b597f8", "0x1407df66e", "reg2"),
    "user_folder": ("0x141b59810", "0x1407df6a7", "reg2"),
    "shared_user_folder": ("0x141b59830", "0x1407df6f3", "reg2"),
    "settings_file": ("0x141b597e8", "0x1407df648", "reg4"),
    "autocreate": ("0x141b597b8", "0x1407df46b", "reg4"),
    "ui_folder": ("0x141ac0298", "0x14014659d", "reg2"),
    "sigraphics_folder": ("0x141ac5ff8", "0x14024a31c", "reg2"),
    "database_folder": ("0x141b5edf0", "0x140fc669b", "reg2"),
    "match_folder": ("0x141b63968", "0x1442e9e2c", "reg2"),
    "comps_folder": ("0x141b5acc0", "0x1408b7b7c", "reg2"),
    "updates_folder": ("0x141b623c8", "0x1440d4c42", "reg2"),
    "resource_root": ("0x141b59bd8", "0x1436a592d", "reg4"),
    "clear_cache": ("0x141b59be8", "0x1436a59bf", "reg4"),
    "temporary_folder_in_user_data_folder": ("0x141b59d70", "0x1436c14df", "reg4"),
    "user_data_location": ("0x141b59d78", "0x1436c14fb", "reg4"),
    "custom_temporary_folder": ("0x141b59d80", "0x1436c1517", "reg4"),
}


def magic_of(path: Path, n: int = 12) -> str:
    try:
        with path.open("rb") as f:
            return f.read(n).hex()
    except OSError as exc:  # pragma: no cover - permissions
        return f"error:{exc.errno}"


def classify(head: bytes) -> str:
    if head[:9] == bytes.fromhex("0201666d662e080000"):
        return "fmf-archive"
    if head[:4] == b"\x02\x01af" or head[:9] == bytes.fromhex("02016166652e080000"):
        return "afe-container"
    if head[:4] == b"cbd.":
        return "cbd-database"
    if head[:4] == b"tad.":
        return "tad-table"
    if head[:5] == b"<?xml":
        return "xml"
    if head[:1] in (b"{", b"["):
        return "json"
    return "other"


def walk_root(base: Path):
    """Non-recursive-then-recursive file inventory, capped for very large trees."""
    files = []
    for p in base.rglob("*"):
        try:
            if p.is_file():
                files.append(p)
        except OSError:
            continue
    return files


def inventory(base: Path, cap_bytes=8 * 1024 * 1024):
    entry = {"path": str(base), "exists": base.exists()}
    if not base.exists():
        return entry
    entry["is_dir"] = base.is_dir()
    if base.is_file():
        entry["size"] = base.stat().st_size
        entry["magic"] = magic_of(base)
        entry["kind"] = classify(bytes.fromhex(entry["magic"]) if len(entry["magic"]) >= 24 else b"")
        return entry
    files = walk_root(base)
    entry["file_count"] = len(files)
    entry["size"] = sum(f.stat().st_size for f in files if f.is_file())
    exts = {}
    kinds = {}
    for f in files:
        exts[f.suffix.lower() or "<none>"] = exts.get(f.suffix.lower() or "<none>", 0) + 1
    entry["extensions"] = dict(sorted(exts.items(), key=lambda kv: -kv[1]))
    # magic census on the head of up to 24 files, prioritising the biggest ones
    sample = sorted(files, key=lambda f: -f.stat().st_size)[:24]
    for f in sample:
        head = bytes.fromhex(magic_of(f, 12))
        kinds[classify(head)] = kinds.get(classify(head), 0) + 1
    entry["magic_sample"] = kinds
    # shallow tree (depth<=2) for orientation
    shallow = []
    for child in sorted(base.iterdir()):
        shallow.append({"name": child.name,
                        "dir": child.is_dir(),
                        "size": None if child.is_dir() else child.stat().st_size})
    entry["children"] = shallow[:40]
    return entry


def main() -> int:
    ap = argparse.ArgumentParser(description="Inventory special-folder resource roots (read-only)")
    ap.add_argument("--xml", default=str(XML_PATH))
    ap.add_argument("--json", default=str(ROOT / "reports/editor_gen/editor_resource_roots.json"))
    args = ap.parse_args()

    xml_path = Path(args.xml)
    tree = ET.parse(xml_path)
    records = tree.getroot().findall(".//list[@id='items']/record")
    results = []
    for rec in records:
        rel = rec.get("path")
        name = rec.get("name")
        resource_root = (rec.get("resource_root", "false").lower() == "true")
        target = (xml_path.parent / rel).resolve()
        item = {
            "declared_path": rel,
            "name": name,
            "resource_root": resource_root,
            "resolved": str(target),
            "reg": None,
        }
        if name and name in REG:
            slot, site, kind = REG[name]
            item["reg"] = {"slot": slot, "site": site, "kind": kind}
        item["inventory"] = inventory(target)
        results.append(item)

    payload = {
        "tool": "editor_resource_roots.py",
        "xml": str(xml_path),
        "declared_records": len(results),
        "roots": results,
    }
    out = Path(args.json)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    for item in results:
        inv = item["inventory"]
        state = "OK " if inv.get("exists") else "MISS"
        print(f"{state} {str(item['name'] or '<unnamed>'):56s} "
              f"{inv.get('file_count', '-')!s:>7} files  {inv.get('size', 0)!s:>12} B  "
              f"{item['declared_path']}")
    print(f"\nwritten: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
