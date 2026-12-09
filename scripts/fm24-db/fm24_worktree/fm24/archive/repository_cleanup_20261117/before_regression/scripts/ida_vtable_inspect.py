"""Dump selected vtables and direct data/code references from editor.i64."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "ida" / "editor.i64"
OUT = ROOT / "reports" / "editor_fmf"

import idapro
idapro.enable_console_messages(True)
rc = idapro.open_database(str(DB), False)
if rc:
    raise SystemExit(f"could not open {DB}: {rc}")

import ida_bytes
import ida_funcs
import ida_name
import idautils
import idc

vtables = [int(arg, 16) for arg in sys.argv[1:]]
records = []
for address in vtables:
    entries = []
    for index in range(40):
        ea = address + index * 8
        value = ida_bytes.get_qword(ea)
        if value in (0, 0xFFFFFFFFFFFFFFFF):
            break
        fn = ida_funcs.get_func(value)
        entries.append({"slot": index, "ea": hex(ea), "value": hex(value),
                        "name": ida_name.get_name(value),
                        "function": hex(fn.start_ea) if fn else None,
                        "function_end": hex(fn.end_ea) if fn else None,
                        "xrefs": [{"from": hex(x.frm), "type": x.type,
                                   "function": hex(ida_funcs.get_func(x.frm).start_ea)
                                   if ida_funcs.get_func(x.frm) else None}
                                  for x in idautils.XrefsTo(ea)]})
    records.append({"vtable": hex(address), "entries": entries})
    print("\nVTABLE", hex(address))
    for entry in entries:
        print(entry)
OUT.mkdir(parents=True, exist_ok=True)
(OUT / "ida_vtables.json").write_text(json.dumps(records, indent=2), encoding="utf-8")
idapro.close_database(False)
