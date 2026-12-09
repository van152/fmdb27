"""Map every `special folders.xml` root to the on-disk location that actually
serves it: either a real directory or a resource-pack (`.fmf`) that carries
matching entry paths.

Read-only. Writes only inside the workspace.

    python -I scripts/editor_root_archive_map.py
"""
import argparse
import json
import sys
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
GAME = Path(r"<steam-lib>/steamapps/common/Football Manager 2024")
CENSUS = ROOT / "reports/editor_gen/b39_evidence/tmp/census.json"
ROOTS = ROOT / "reports/editor_gen/editor_resource_roots.json"

# declared root (relative to the FM data folder) -> prefix to look for inside archives
PREFIX_HINTS = {
    "comp editor": ["comp editor/"],
    "sitoolkit": ["sitoolkit/"],
    "sigraphics": ["sigraphics/"],
    "database/resources": ["resources/"],
    "simatch": ["simatch/"],
    "simatchshared": ["simatchshared/"],
    "game/graphics/pictures/__restricted__": ["graphics/pictures/__restricted__/"],
    "game/graphics/pictures/kits": ["graphics/pictures/kits/"],
    "game/graphics/pictures/logos": ["graphics/pictures/logos/"],
    "game/graphics/pictures/icons": ["graphics/pictures/icons/"],
    "game/graphics/pictures/players": ["graphics/pictures/players/"],
    "shared": ["shared/"],
    "fmgameextras": ["fmgameextras/"],
    "game/updates": ["updates/"],
    "database": ["db/"],
}


def load_census():
    c = json.load(open(CENSUS, encoding="utf8"))
    archives = {}
    for e in c:
        if e.get("container") != "fmf.":
            continue
        archives[e["path"].replace(chr(92), "/")] = e
    return archives


def prefix_counts(entry, prefixes):
    counts = {p: 0 for p in prefixes}
    for x in entry.get("_entries", []):
        p = x["path"]
        for pref in prefixes:
            if p.startswith(pref):
                counts[pref] += 1
    return counts


def folder_guess(declared: str) -> str:
    d = declared.split("data/", 1)[-1]
    return d


def main() -> int:
    ap = argparse.ArgumentParser(description="special-folder root -> archive provider map")
    ap.add_argument("--json", default=str(ROOT / "reports/editor_gen/editor_root_archive_map.json"))
    args = ap.parse_args()

    roots = json.load(open(ROOTS, encoding="utf8"))["roots"]
    archives = load_census()
    out = []
    for item in roots:
        declared = folder_guess(item["declared_path"])
        key = declared.replace("{$CLASS}", "pc").replace("{$PLATFORM}", "pc")
        prefixes = PREFIX_HINTS.get(declared, [key + "/"])
        row = {
            "name": item["name"],
            "declared": declared,
            "exists_on_disk": item["inventory"]["exists"],
            "resource_root": item["resource_root"],
            "providers": [],
        }
        for aname, entry in sorted(archives.items()):
            c = prefix_counts(entry, prefixes)
            hit = {p: n for p, n in c.items() if n}
            if hit:
                row["providers"].append({"archive": aname, "match": hit,
                                         "archive_entries": entry.get("entry_count")})
        if item["inventory"]["exists"]:
            inv = item["inventory"]
            row["on_disk"] = {"file_count": inv.get("file_count"), "size": inv.get("size"),
                              "extensions": dict(list(inv.get("extensions", {}).items())[:8]),
                              "magic_sample": inv.get("magic_sample")}
        out.append(row)

    payload = {"tool": "editor_root_archive_map.py", "root_count": len(out), "mapping": out}
    dest = Path(args.json)
    dest.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    for row in out:
        prov = ", ".join(f"{p['archive']}({sum(p['match'].values())})" for p in row["providers"]) or "-"
        disk = "disk" if row["exists_on_disk"] else "virtual"
        print(f"{row['declared']:46s} {disk:8s} {row['name'] or '<unnamed>':28s} {prov}")
    print(f"\nwritten: {dest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
