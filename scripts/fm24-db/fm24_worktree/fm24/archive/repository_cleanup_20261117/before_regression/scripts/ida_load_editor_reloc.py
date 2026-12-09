"""Map editor.exe's discardable-but-referenced .reloc code into its IDB."""
from pathlib import Path

import pefile

ROOT = Path(__file__).resolve().parents[1]
EXE = ROOT / "input" / "editor.exe"
DB = ROOT / "ida" / "editor.i64"

import idapro
idapro.enable_console_messages(True)
rc = idapro.open_database(str(DB), False)
if rc:
    raise SystemExit(f"could not open {DB}: {rc}")

import ida_auto
import ida_bytes
import ida_funcs
import ida_segment
import ida_ua
import idc

pe = pefile.PE(str(EXE), fast_load=True)
section = next(s for s in pe.sections if s.Name.rstrip(b"\0") == b".reloc")
base = pe.OPTIONAL_HEADER.ImageBase
start = base + section.VirtualAddress
# The PE has an overlapping .data section at this RVA; stop before it.
end = base + next(s.VirtualAddress for s in pe.sections if s.Name.rstrip(b"\0") == b".data")
existing = ida_segment.getseg(start)
if existing:
    print("Segment already mapped", hex(existing.start_ea), hex(existing.end_ea))
else:
    ok = ida_segment.add_segm(0, start, end, ".reloc_code", "CODE", ida_segment.ADDSEG_QUIET)
    print("add_segm", ok, hex(start), hex(end), flush=True)
    if not ok:
        idapro.close_database(False)
        raise SystemExit("failed to add .reloc code segment")
    segment = ida_segment.getseg(start)
    print("segment", hex(segment.start_ea), hex(segment.end_ea), segment.bitness, segment.perm, flush=True)
    raw = EXE.read_bytes()
    payload = raw[section.PointerToRawData:section.PointerToRawData + (end - start)]
    payload = payload.ljust(end - start, b"\0")
    ok = ida_bytes.put_bytes(start, payload)
    print("put_bytes", ok, len(payload), flush=True)
    if not ok:
        idapro.close_database(False)
        raise SystemExit("failed to populate .reloc code segment")

# Create entries at a representative thunk target so the new segment is proven usable.
for target in (0x14362CD60, 0x14362CF40, 0x14362E660, 0x143637BE0):
    ea = target
    for _ in range(64):
        if ida_ua.create_insn(ea) == 0:
            break
        if idc.print_insn_mnem(ea).lower() == "ret":
            ea += idc.get_item_size(ea)
            break
        ea += idc.get_item_size(ea)
    if ida_funcs.get_func(target) is None and ea > target:
        ida_funcs.add_func(target, ea)
    print("entry", hex(target), "end", hex(ea), "first", idc.generate_disasm_line(target, 0), flush=True)
ida_auto.auto_wait()
idapro.close_database(True)
print("Saved", DB)
