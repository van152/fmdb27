"""Extract the editor-facing resource packs (comp editor.fmf, resources.fmf)
into the workspace using the existing read-only FMF reader.

Outputs under resources_modding/<stem>/..., index JSON under reports/.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GAME = Path(r"<steam-lib>/steamapps/common/Football Manager 2024")
sys.path.insert(0, str(ROOT / "scripts"))
sys.stdout.reconfigure(encoding="utf-8")
from modding_read_fmf import inspect  # noqa: E402

TARGETS = [
    GAME / "data" / "comp editor.fmf",
    GAME / "data" / "database" / "resources.fmf",
]

def main():
    results = []
    for target in TARGETS:
        print(f"[extract] {target.name} ({target.stat().st_size:,} bytes)")
        info = inspect(target, extract=True)
        info.pop("entries", None)  # full per-entry index goes to its own file
        entries_file = ROOT / "reports" / f"editor_pack_{target.stem.replace(' ', '_')}.json"
        entries_file.write_text(json.dumps(inspect(target, extract=False), indent=1, ensure_ascii=False), encoding="utf-8")
        info["entry_index"] = entries_file.name
        results.append(info)
        print(f"  entries={info['entry_count']} extensions={info['extensions']}")
    out = ROOT / "reports" / "editor_packs_summary.json"
    out.write_text(json.dumps(results, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"[done] summary -> {out}")

if __name__ == "__main__":
    main()
