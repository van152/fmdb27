#!/usr/bin/env python3
"""Build a read-only static RTTI/vtable inventory for the FM27 editor/action handlers."""
import json, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
from t25_re_toolkit import PluginToolkit
OUT = Path(__file__).resolve().parent
TELEMETRY_RVA = 0x041805F0

tk = PluginToolkit()
try:
    names = [n for n in tk.get_all_rtti() if ("ACTION_UI_HANDLER_SERVER" in n or "IN_GAME_EDITOR" in n or ("EDITOR" in n and "ACTION" in n))]
    # Each catalog row denotes an RTTI class. Entries not ending in SERVER are
    # retained as editor-related candidates, not asserted as executable handlers.
    records = []
    for name in names:
        td, vtables = tk.resolve_vtable(name, 20)
        vts = []
        for vt in vtables:
            funcs = vt.get("vfuncs", [])
            vts.append({"vtable_rva": vt.get("vt_rva"), "this_offset": vt.get("offset"),
                        "vfunc_rvas": funcs,
                        "vfunc_7_rva": funcs[7] if len(funcs) > 7 else None})
        records.append({"class_name_mangled": name, "category": "server_handler" if "ACTION_UI_HANDLER_SERVER" in name else "editor_candidate",
                        "type_descriptor_rva": td, "vtables": vts,
                        "core_function_candidates": sorted({v["vfunc_7_rva"] for v in vts if v["vfunc_7_rva"]}),
                        "field_offsets": [], "field_offsets_note": "Not inferred from RTTI alone; only populated when supported by cited disassembly."})
    telemetry = tk.xref_call(TELEMETRY_RVA, limit=10000)
    doc = {"binary": {"path": r"<game-root>\\Football Manager 27\\fm_Data\\Plugins\\x86_64\\game_plugin.dll", "rva_image_size": "0x1849A000", "timestamp": "0x6AFF57A2"},
           "method": "Static PE/RTTI scan; no process modification", "counts": {"matched_rtti_classes":len(records), "server_handler_classes":sum(x['category']=='server_handler' for x in records), "telemetry_xref_functions":len({x.get('func') for x in telemetry if x.get('func')})},
           "telemetry_xref_0x041805F0": telemetry, "classes": records,
           "limitations": ["RTTI candidates do not prove the class is the official In-Game Editor.", "vfunc[7] is reported as a positional candidate only; virtual slot semantics need disassembly/call-site confirmation.", "This scan does not identify runtime object instances or infer unverified field offsets."]}
    (OUT / "editor_handlers_catalog.json").write_text(json.dumps(doc, indent=2), encoding="utf-8")
finally:
    tk.close()
