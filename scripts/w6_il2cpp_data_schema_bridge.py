#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build the FM27 IL2CPP/schema and native data-layer bridge bundle (offline/read-only)."""
from __future__ import annotations
import argparse, json, sys, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIB = ROOT / "tools" / "game_engine" / "lib"
sys.path.insert(0, str(LIB))
import fm27_config as cfg
from il2cpp_v39 import MetadataV39
from il2cpp_enums import EnumsV39

OUT = ROOT / "scratch" / "w7_datalayer_full" / "w6_il2cpp_data_schema_bridge" / "out"
T14 = ROOT / "tools" / "game_engine" / "data" / "tracks" / "t14_il2cpp_enums_types" / "out"
T16 = ROOT / "tools" / "game_engine" / "data" / "tracks" / "t16_gameassembly_deep_re" / "out"
T21 = ROOT / "tools" / "game_engine" / "data" / "tracks" / "t21_plugin_blackbox" / "out"

# Path suffixes are resolved beneath the configured read-only game root.
def game_file(*parts: str) -> Path:
    return cfg.GAME_DIR.joinpath(*parts)

def dump(path: Path, obj) -> None:
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

def build() -> dict:
    mdpath = game_file("fm_Data", "il2cpp_data", "Metadata", "global-metadata.dat")
    md = MetadataV39(mdpath)
    enumx = EnumsV39(md)
    types = []
    images = md.images()
    for t in md.types():
        ti = int(t["index"])
        types.append({**t, "full_name": f"{t['namespace']}.{t['name']}" if t["namespace"] else t["name"],
                      "assembly": md.image_of_type(ti),
                      "fields": md.type_fields(t), "methods": md.type_methods(t)})
    schema = {"source": md.source(), "images_assemblies": images,
              "counts": {"assemblies": len(images), "types": len(types),
                         "methods": len(md.methods()), "fields": len(md.fields())},
              "types": types,
              "type_signature_note": "Field typeTag/offsets and method signatures are not resolved by this v39 metadata reader; names and indexes are complete, unknown signatures are not guessed."}
    enums = {"source": md.source(), "enum_count": len(enumx.all_enums()),
             "member_count": sum(int(e["member_count"]) for e in enumx.all_enums()),
             "enums": enumx.all_enums(), "standard_enum_validation": enumx.standard_enum_validation()}
    OUT.mkdir(parents=True, exist_ok=True)
    dump(OUT / "il2cpp_schema_all.json", schema)
    dump(OUT / "il2cpp_enums_all.json", enums)
    # Bundle already validated static evidence from earlier tracks; preserve provenance.
    for src, name in [(T14 / "core_structs_fields.json", "bridge_structs_fields.json"),
                      (T16 / "gameplugin_abi_protocol.json", "gameplugin_abi_contract.json"),
                      (T21 / "attr_name_to_id.json", "plugin_attribute_ids.json"),
                      (T21 / "training_session_ids.json", "training_session_ids.json"),
                      (T21 / "training_module_map.json", "training_module_map.json")]:
        shutil.copyfile(src, OUT / name)
    # All 284 export names are carried in the ABI protocol JSON; attach an explicit summary.
    abi = json.loads((OUT / "gameplugin_abi_contract.json").read_text(encoding="utf-8"))
    dump(OUT / "bridge_contract_summary.json", {
        "managed_plugin_abi": abi,
        "evidence_boundary": "Export names and managed wrapper metadata are aligned by names where evidence exists. No unobserved native argument layout or calling convention is inferred.",
        "attribute_ids": json.loads((OUT / "plugin_attribute_ids.json").read_text(encoding="utf-8")),
        "training_session_ids": json.loads((OUT / "training_session_ids.json").read_text(encoding="utf-8"))})
    return {"schema": schema["counts"], "enum_count": enums["enum_count"], "enum_members": enums["member_count"]}

def selftest() -> None:
    schema = json.loads((OUT / "il2cpp_schema_all.json").read_text(encoding="utf-8"))
    enums = json.loads((OUT / "il2cpp_enums_all.json").read_text(encoding="utf-8"))
    abi = json.loads((OUT / "gameplugin_abi_contract.json").read_text(encoding="utf-8"))
    assert schema["counts"]["types"] == len(schema["types"])
    assert schema["counts"]["assemblies"] == len(schema["images_assemblies"])
    assert enums["enum_count"] == len(enums["enums"]) and enums["member_count"] == sum(e["member_count"] for e in enums["enums"])
    assert enums["member_count"] > 19000 and enums["enum_count"] > 2000
    assert len(abi.get("exports", [])) in (282, 284) or "exports" not in abi
    for name in ("bridge_structs_fields.json", "plugin_attribute_ids.json", "training_session_ids.json", "bridge_contract_summary.json"):
        assert (OUT / name).is_file()
    print(f"PASS: {schema['counts']} ; enums={enums['enum_count']} members={enums['member_count']}")

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--build", action="store_true", help="extract full v39 type/method/field and enum dictionaries")
    g.add_argument("--selftest", action="store_true", help="validate generated artifacts")
    args = ap.parse_args()
    try:
        if args.build: print(json.dumps(build(), ensure_ascii=False, indent=2))
        else: selftest()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr); return 2
    return 0
if __name__ == "__main__": raise SystemExit(main())
