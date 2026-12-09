"""Merge exe-recovered enum tables (reports/editor_schema/enum_extras.json)
into the schema master index, then refresh meta and regenerate derived stats.

enum_extras.json entries carry a provenance field which is preserved.
master.json is rewritten in place (workspace only).
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MASTER = ROOT / "reports" / "editor_schema" / "master.json"
EXTRAS = ROOT / "reports" / "editor_schema" / "enum_extras.json"
sys.stdout.reconfigure(encoding="utf-8")

def main():
    master = json.loads(MASTER.read_text(encoding="utf-8"))
    extras = json.loads(EXTRAS.read_text(encoding="utf-8"))
    enums = master.setdefault("enums", {})
    added, replaced = [], []
    for code, info in extras.items():
        if code in enums:
            replaced.append(code)
        else:
            added.append(code)
        enums[code] = info
    # refresh unresolved refs list
    unresolved = [c for c in master["meta"].get("enum_refs_unresolved", []) if c not in extras]
    master["meta"]["enum_tables"] = len(enums)
    master["meta"]["enum_refs_unresolved"] = unresolved
    master["meta"]["enum_extras_merged"] = {"added": added, "replaced": replaced,
                                            "source": "reports/editor_schema/enum_extras.json (editor.exe 逆向)"}
    MASTER.write_text(json.dumps(master, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"[merged] added={len(added)} replaced={len(replaced)} "
          f"total_enums={len(enums)} unresolved={unresolved}")

if __name__ == "__main__":
    main()
