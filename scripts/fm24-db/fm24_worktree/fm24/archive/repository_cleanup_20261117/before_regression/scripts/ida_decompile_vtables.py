"""Resolve virtual-method stubs in selected editor.exe vtables and decompile them."""
import json
import sys
from pathlib import Path

import pefile

ROOT = Path(__file__).resolve().parents[1]
EXE = ROOT / "input" / "editor.exe"
DB = ROOT / "ida" / "editor.i64"
OUT = ROOT / "reports" / "editor_fmf"
pe = pefile.PE(str(EXE), fast_load=True)
raw = EXE.read_bytes()
image_base = pe.OPTIONAL_HEADER.ImageBase
vtables = [int(arg, 16) for arg in sys.argv[1:]]
print("VTABLE_ARGS", [hex(value) for value in vtables], flush=True)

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


def in_exec_section(va):
    rva = va - image_base
    return any(s.Characteristics & 0x20000000 and
               s.VirtualAddress <= rva < s.VirtualAddress + max(s.SizeOfRawData, s.Misc_VirtualSize)
               for s in pe.sections)


def resolve_stub(va):
    chain = [va]
    for _ in range(8):
        if idc.print_insn_mnem(chain[-1]).lower() != "jmp":
            break
        if idc.get_operand_type(chain[-1], 0) != idc.o_near:
            break
        target = idc.get_operand_value(chain[-1], 0)
        if target == chain[-1] or not in_exec_section(target):
            break
        chain.append(target)
    return chain[-1], chain


def ensure_function(va):
    fn = ida_funcs.get_func(va)
    if fn:
        return fn
    ea = va
    for _ in range(512):
        size = ida_ua.create_insn(ea)
        if not size:
            break
        mnemonic = idc.print_insn_mnem(ea).lower()
        ea += size
        if mnemonic in ("ret", "retn", "int3"):
            break
    ida_funcs.add_func(va, ida_idaapi.BADADDR)
    return ida_funcs.get_func(va)

records = []
for vtable in vtables:
    try:
        offset = pe.get_offset_from_rva(vtable - image_base)
    except Exception as exc:
        print("VTABLE_OFFSET_FAIL", hex(vtable), repr(exc), flush=True)
        continue
    print("VTABLE_OFFSET", hex(vtable), hex(offset), "rawlen", len(raw), flush=True)
    entries = []
    seen_targets = set()
    for slot in range(48):
        value = int.from_bytes(raw[offset + slot * 8:offset + slot * 8 + 8], "little")
        if value in (0, 0xFFFFFFFFFFFFFFFF):
            break
        if not in_exec_section(value):
            continue
        target, chain = resolve_stub(value)
        if target in seen_targets:
            continue
        seen_targets.add(target)
        fn = ensure_function(target)
        if not fn:
            entries.append({"slot": slot, "vtable_pointer": hex(value), "chain": [hex(x) for x in chain],
                            "error": "could not establish function"})
            continue
        calls = []
        for item in idautils.FuncItems(fn.start_ea):
            if idc.print_insn_mnem(item).lower() != "call":
                continue
            for callee_ea in idautils.CodeRefsFrom(item, False):
                callee = ida_funcs.get_func(callee_ea)
                calls.append({"at": hex(item), "target": hex(callee_ea),
                              "function": hex(callee.start_ea) if callee else None,
                              "name": ida_name.get_name(callee.start_ea) if callee else ida_name.get_name(callee_ea)})
        try:
            pseudocode = str(ida_hexrays.decompile(fn.start_ea))
        except Exception as exc:
            pseudocode = f"DECOMPILE ERROR: {exc!r}"
        entries.append({"slot": slot, "vtable_pointer": hex(value), "chain": [hex(x) for x in chain],
                        "function": hex(fn.start_ea), "end": hex(fn.end_ea),
                        "name": ida_name.get_name(fn.start_ea), "calls": calls, "pseudocode": pseudocode})
        print("VTABLE", hex(vtable), "slot", slot, "chain", " -> ".join(hex(x) for x in chain),
              "function", hex(fn.start_ea), hex(fn.end_ea), flush=True)
    records.append({"vtable": hex(vtable), "methods": entries})
OUT.mkdir(parents=True, exist_ok=True)
(OUT / "ida_vtable_methods.json").write_text(json.dumps(records, indent=2, ensure_ascii=False), encoding="utf-8")
idapro.close_database(True)
print("Saved vtable method pseudocode")
