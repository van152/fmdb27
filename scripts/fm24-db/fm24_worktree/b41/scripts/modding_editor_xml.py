"""Full-field parser for FM24 editor-data XML files (the format the pre-game
Editor saves, e.g. Documents/Sports Interactive/Football Manager 2024/editor
data/*.xml).

For every input XML it produces:
  - a complete tree dump  (reports/editor_data/<name>.tree.json)
  - a flat field table    (reports/editor_data/<name>.fields.json)
  - statistics (tag counts, distinct ids, nesting depth)

Read-only: never writes to the source folder. Handles arbitrary element tags
(record/list/integer/string/boolean/unsigned/large/real/...).
"""
import argparse
import json
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EDITOR_DATA = Path.home() / "Documents" / "Sports Interactive" / "Football Manager 2024" / "editor data"
OUT = ROOT / "reports" / "editor_data"
sys.stdout.reconfigure(encoding="utf-8")

SCALAR_TAGS = {"integer", "unsigned", "large", "string", "boolean", "real",
               "date", "time", "translation", "flags"}

def parse_elem(elem, path, depth, fields, stats):
    """Depth-first conversion producing tree dict and flat field rows."""
    tag = elem.tag
    stats["tags"][tag] += 1
    stats["max_depth"] = max(stats["max_depth"], depth)
    node = {"tag": tag}
    node.update(elem.attrib)
    text = (elem.text or "").strip()
    if text:
        node["text"] = text
        stats["texts"] += 1
    row = None
    if tag in SCALAR_TAGS or (tag not in ("record", "list") and not len(elem)):
        row = {"path": path, "tag": tag, "id": elem.get("id"),
               "attrs": {k: v for k, v in elem.attrib.items() if k not in ("id",)},
               "value": elem.get("value"), "text": text or None,
               "line": None}
        fields.append(row)
    children = []
    child_index = Counter()
    for child in elem:
        child_index[child.tag] += 1
        cid = child.get("id")
        cpath = f"{path}/{child.tag}"
        if cid:
            cpath += f"[{cid}]"
        occ = child_index[child.tag]
        if occ > 1:
            cpath += f"#{occ}"
        children.append(parse_elem(child, cpath, depth + 1, fields, stats))
    if children:
        node["children"] = children
    return node

def parse_file(path):
    try:
        tree = ET.parse(path)
    except ET.ParseError as exc:
        return None, f"XML parse error: {exc}"
    stats = {"tags": Counter(), "max_depth": 0, "texts": 0}
    fields = []
    root = parse_elem(tree.getroot(), "", 0, fields, stats)
    stats["tags"] = dict(stats["tags"])
    stats["distinct_ids"] = sorted({f["id"] for f in fields if f["id"]})
    stats["field_rows"] = len(fields)
    return {"root": root, "stats": stats, "fields": fields}, None

def main():
    ap = argparse.ArgumentParser(description="Dump all fields from editor-data XML files")
    ap.add_argument("inputs", nargs="*", help="XML files; default scans editor data folder")
    ap.add_argument("--limit", type=int, default=None, help="max files to process")
    args = ap.parse_args()

    if args.inputs:
        targets = [Path(p) for p in args.inputs]
    else:
        targets = sorted(p for p in EDITOR_DATA.glob("*.xml"))
        if args.limit:
            targets = targets[:args.limit]
    OUT.mkdir(parents=True, exist_ok=True)

    index = []
    for path in targets:
        size = path.stat().st_size
        result, err = parse_file(path)
        name = path.stem
        if err:
            index.append({"file": str(path), "bytes": size, "error": err})
            print(f"[fail] {path.name}: {err}")
            continue
        tree_file = OUT / f"{name}.tree.json"
        fields_file = OUT / f"{name}.fields.json"
        tree_file.write_text(json.dumps(result["root"], indent=1, ensure_ascii=False), encoding="utf-8")
        fields_file.write_text(json.dumps(result["fields"], indent=1, ensure_ascii=False), encoding="utf-8")
        index.append({"file": str(path), "bytes": size,
                      "field_rows": result["stats"]["field_rows"],
                      "max_depth": result["stats"]["max_depth"],
                      "tags": result["stats"]["tags"],
                      "distinct_ids": result["stats"]["distinct_ids"],
                      "outputs": [tree_file.name, fields_file.name]})
        print(f"[ok] {path.name}: {result['stats']['field_rows']} fields, "
              f"depth {result['stats']['max_depth']}, ids {len(result['stats']['distinct_ids'])}")

    # merge into the existing index so partial reruns don't drop other files
    index_path = OUT / "index.json"
    merged = {}
    if index_path.exists():
        try:
            for entry in json.loads(index_path.read_text(encoding="utf-8")):
                merged[entry.get("file")] = entry
        except (json.JSONDecodeError, AttributeError):
            merged = {}
    for entry in index:
        merged[entry.get("file")] = entry
    index_path.write_text(json.dumps(list(merged.values()), indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"[done] {len(targets)} files -> {OUT}")

if __name__ == "__main__":
    main()
