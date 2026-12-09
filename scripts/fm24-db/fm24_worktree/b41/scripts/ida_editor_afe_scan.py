"""Disassemble/decompile editor.exe code containing afe./fmf. magic constants."""
import json
from pathlib import Path

import pefile

ROOT = Path(__file__).resolve().parents[1]
EXE = ROOT / "input" / "editor.exe"
DB = ROOT / "ida" / "editor.i64"
REPORT = ROOT / "reports" / "editor_fmf"

import idapro
idapro.enable_console_messages(True)
rc = idapro.open_database(str(DB), False)
if rc:
    raise SystemExit(f"could not open {DB}: {rc}")

import ida_auto
import ida_bytes
import ida_funcs
import ida_hexrays
import ida_name
import idautils
import idc
ida_auto.auto_wait()

pe = pefile.PE(str(EXE), fast_load=True)
raw = EXE.read_bytes()
records = []
for marker in (b"afe.", b"fmf."):
    offset = 0
    while True:
        offset = raw.find(marker, offset)
        if offset < 0:
            break
        section = next((s for s in pe.sections
                        if s.PointerToRawData <= offset < s.PointerToRawData + s.SizeOfRawData), None)
        if section:
            ea = pe.OPTIONAL_HEADER.ImageBase + section.VirtualAddress + offset - section.PointerToRawData
            fn = ida_funcs.get_func(ea)
            record = {"raw_offset": hex(offset), "ea": hex(ea), "magic_bytes": marker.decode(),
                      "function": hex(fn.start_ea) if fn else None,
                      "function_end": hex(fn.end_ea) if fn else None,
                      "function_name": ida_name.get_name(fn.start_ea) if fn else None,
                      "instructions": []}
            if fn:
                for item in idautils.FuncItems(fn.start_ea):
                    if abs(item - ea) <= 96:
                        record["instructions"].append({"ea": hex(item), "line": idc.generate_disasm_line(item, 0)})
                try:
                    cfunc = ida_hexrays.decompile(fn.start_ea)
                    record["decompilation"] = str(cfunc) if cfunc else None
                except Exception as exc:
                    record["decompilation_error"] = repr(exc)
            records.append(record)
        offset += 1

REPORT.mkdir(parents=True, exist_ok=True)
out = REPORT / "ida_editor_afe_functions.json"
out.write_text(json.dumps(records, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"Found {len(records)} code occurrences -> {out}")
for record in records:
    print("\nMATCH", record["raw_offset"], record["ea"], record["magic_bytes"],
          record["function"], record["function_end"], record["function_name"])
    for insn in record["instructions"]:
        print(insn["ea"], insn["line"])
    print((record.get("decompilation") or "")[:12000])
idapro.close_database(False)
