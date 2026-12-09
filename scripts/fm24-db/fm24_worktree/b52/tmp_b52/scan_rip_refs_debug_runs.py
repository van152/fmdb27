from __future__ import annotations
import json
import struct
from pathlib import Path

import capstone
from capstone import x86_const
import pefile

ROOT = Path(__file__).resolve().parents[1]
PE_PATH = ROOT / "input" / "editor.exe"
OUT = ROOT / "tmp_b52" / "debug_runs_rip_refs.json"
TABLES = [
    ("debug_run_96", 0x1417D6DD0, 96),
    ("debug_run_762", 0x141943E40, 762),
]
raw = PE_PATH.read_bytes()
pe = pefile.PE(str(PE_PATH), fast_load=True)
base = pe.OPTIONAL_HEADER.ImageBase
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
md.detail = True
md.skipdata = True
ranges = [(name, start - 8, start + count * 8) for name, start, count in TABLES]
ranges.append(("debug_global_slot_1419488d0", 0x1419488D0, 0x1419488D8))
hits = []
section_stats = []

for sec in pe.sections:
    if not sec.Characteristics & 0x20000000:
        continue
    va = base + sec.VirtualAddress
    buf = raw[sec.PointerToRawData:sec.PointerToRawData + sec.SizeOfRawData]
    decoded = 0
    for insn in md.disasm(buf, va):
        decoded += 1
        if insn.id == 0:
            continue
        for op_index, op in enumerate(insn.operands):
            if op.type != x86_const.X86_OP_MEM or op.mem.base != x86_const.X86_REG_RIP:
                continue
            target = insn.address + insn.size + op.mem.disp
            for name, begin, end in ranges:
                if begin <= target < end:
                    hits.append({"table": name, "target_va": hex(target), "source_va": hex(insn.address),
                                 "instruction": insn.mnemonic + " " + insn.op_str,
                                 "source_section": sec.Name.rstrip(b"\x00").decode(errors="replace"),
                                 "operand_index": op_index})
    section_stats.append({"section": sec.Name.rstrip(b"\x00").decode(errors="replace"),
                          "start_va": hex(va), "size_raw": sec.SizeOfRawData,
                          "decoded_instructions_or_data": decoded})

literal_hits = []
for name, start, count in TABLES:
    values = {start - 8: "begin_minus8", start: "start", start + 80 * 8: "slot80_cell", start + (count - 1) * 8: "last_cell", start + count * 8: "end"}
    for va, role in values.items():
        needle = struct.pack("<Q", va)
        pos = 0
        offsets = []
        while True:
            pos = raw.find(needle, pos)
            if pos < 0:
                break
            offsets.append(pos)
            pos += 1
        literal_hits.append({"table": name, "role": role, "value": hex(va), "raw_file_offsets": [hex(x) for x in offsets[:20]], "count": len(offsets)})

result = {"pe_sha256": __import__("hashlib").sha256(raw).hexdigest(), "exec_sections": section_stats,
          "rip_relative_refs_into_untyped_debug_runs": hits, "rip_relative_hit_count": len(hits),
          "literal_qword_searches": literal_hits,
          "limits": "Linear Capstone sweep with skipdata is heuristic; a hit is a candidate code reference, and no hit does not prove no indirect/indexed use."}
OUT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
print(json.dumps({"sections": section_stats, "rip_relative_hit_count": len(hits), "hits": hits,
                  "literal_qword_searches": literal_hits}, indent=2))
print("wrote", OUT)
