"""Read-only inventory of FM24 mod surfaces; writes only workspace reports."""
import collections
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(r"<steam-lib>/steamapps/common/Football Manager 2024")
USER = Path.home() / "Documents/Sports Interactive/Football Manager 2024"
OUT = Path(__file__).resolve().parents[1] / "reports"

files = list((ROOT / "data").rglob("*"))
files = [p for p in files if p.is_file()]
extensions = collections.Counter(p.suffix.lower() for p in files)
archives = []
for p in files:
    if p.suffix.lower() == ".fmf":
        with p.open("rb") as f:
            header = f.read(96)
        archives.append({"path": str(p.relative_to(ROOT)), "size": p.stat().st_size,
                         "header_hex": header.hex()})
user_dirs = {}
for name in ("skins", "editor data", "scripted_edit", "tactical_styles", "languages", "tests"):
    folder = USER / name
    found = [p for p in folder.rglob("*") if p.is_file()] if folder.exists() else []
    user_dirs[name] = {"count": len(found), "extensions": dict(collections.Counter(p.suffix.lower() for p in found)),
                       "samples": [str(p.relative_to(USER)) for p in found[:12]]}
loose = [str(p.relative_to(ROOT)) for p in files
         if p.suffix.lower() in (".xml", ".lua", ".py", ".js", ".jsb", ".lnc", ".edt")]
result = {"game_root": str(ROOT), "files_count": len(files), "extensions": dict(extensions),
          "archives": archives, "loose_text_or_script_candidates": loose,
          "user_data": user_dirs, "game_modified": False}
(OUT / "modding_inventory.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({"files_count": len(files), "extensions": dict(extensions),
                  "archives": [{"path": a["path"], "size": a["size"]} for a in archives],
                  "archive_header_samples": archives[:3], "user_data": user_dirs}, ensure_ascii=False, indent=2))
