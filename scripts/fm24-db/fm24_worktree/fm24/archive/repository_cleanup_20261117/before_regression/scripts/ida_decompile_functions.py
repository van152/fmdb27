"""Decompile selected functions and list direct call targets from the editor IDB."""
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

import ida_auto
import ida_funcs
import ida_hexrays
import ida_idaapi
import ida_name
import ida_ua
import idautils
import idc
ida_auto.auto_wait()

addresses = [int(arg, 16) for arg in sys.argv[1:]]
records = []
for address in addresses:
    fn = ida_funcs.get_func(address)
    if not fn:
        # Vtable-only methods are often not auto-created as functions. Decode
        # the entry point, ask IDA to infer a function end, then wait for analysis.
        for ea in range(address, address + 0x80):
            if ida_ua.create_insn(ea) == 0:
                break
        ida_funcs.add_func(address, ida_idaapi.BADADDR)
        ida_auto.plan_and_wait(address, address + 0x400)
        fn = ida_funcs.get_func(address)
    if not fn:
        records.append({"address": hex(address), "error": "could not create function"})
        continue
    calls = []
    for item in idautils.FuncItems(fn.start_ea):
        if idc.print_insn_mnem(item).lower() not in ("call", "jmp"):
            continue
        for target in idautils.CodeRefsFrom(item, False):
            callee = ida_funcs.get_func(target)
            calls.append({"at": hex(item), "target": hex(target),
                          "callee": hex(callee.start_ea) if callee else None,
                          "name": ida_name.get_name(callee.start_ea) if callee else ida_name.get_name(target),
                          "line": idc.generate_disasm_line(item, 0)})
    try:
        pseudocode = str(ida_hexrays.decompile(fn.start_ea))
    except Exception as exc:
        pseudocode = f"DECOMPILE ERROR: {exc!r}"
    records.append({"address": hex(address), "function": hex(fn.start_ea), "end": hex(fn.end_ea),
                    "name": ida_name.get_name(fn.start_ea), "calls": calls, "pseudocode": pseudocode})
    print(f"\n===== {hex(fn.start_ea)} {ida_name.get_name(fn.start_ea)} [{hex(fn.end_ea)}] =====")
    print("CALLS", json.dumps(calls, indent=2))
    print(pseudocode)
OUT.mkdir(parents=True, exist_ok=True)
(OUT / "ida_selected_functions.json").write_text(json.dumps(records, indent=2, ensure_ascii=False), encoding="utf-8")
idapro.close_database(False)
