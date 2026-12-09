"""Inspect vtables in editor.exe raw bytes, including unloaded data sections."""
import json
import sys
from pathlib import Path

import pefile

ROOT = Path(__file__).resolve().parents[1]
EXE = ROOT / "input" / "editor.exe"
pe = pefile.PE(str(EXE), fast_load=True)
raw = EXE.read_bytes()
base = pe.OPTIONAL_HEADER.ImageBase
addresses = [int(arg, 16) for arg in sys.argv[1:]]
records = []
for address in addresses:
    rva = address - base
    try:
        offset = pe.get_offset_from_rva(rva)
    except Exception as exc:
        print(hex(address), "not mapped", exc)
        continue
    entries = []
    for index in range(40):
        pos = offset + index * 8
        if pos + 8 > len(raw):
            break
        value = int.from_bytes(raw[pos:pos + 8], "little")
        if value == 0 or value == 0xFFFFFFFFFFFFFFFF:
            break
        target_rva = value - base if value >= base else None
        target_section = next((s.Name.rstrip(b"\0").decode(errors="replace") for s in pe.sections
                               if target_rva is not None and s.VirtualAddress <= target_rva < s.VirtualAddress + max(s.Misc_VirtualSize, s.SizeOfRawData)), None)
        entries.append({"slot": index, "file_offset": hex(pos), "value": hex(value),
                        "section": target_section})
    records.append({"vtable": hex(address), "raw_offset": hex(offset), "section":
                    next((s.Name.rstrip(b"\0").decode(errors="replace") for s in pe.sections
                          if s.VirtualAddress <= rva < s.VirtualAddress + max(s.Misc_VirtualSize, s.SizeOfRawData)), None),
                    "entries": entries})
    print("\nVTABLE", hex(address), "raw", hex(offset))
    for entry in entries:
        print(entry)
OUT = ROOT / "reports" / "editor_fmf" / "raw_vtables.json"
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(records, indent=2), encoding="utf-8")
