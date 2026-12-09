from __future__ import annotations
import json
import struct
from collections import Counter
from pathlib import Path

import capstone
import pefile

ROOT = Path(__file__).resolve().parents[1]
PE_PATH = ROOT / "input" / "editor.exe"
START = 0x1417D6DD0
COUNT = 96
OUT = ROOT / "tmp_b52" / "debug96_disasm.json"

pe = pefile.PE(str(PE_PATH), fast_load=True)
raw = PE_PATH.read_bytes()
base = pe.OPTIONAL_HEADER.ImageBase
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
md.detail = True

def raw_offset(va: int) -> int:
    rva = va - base
    return pe.get_offset_from_rva(rva)

targets = [struct.unpack_from("<Q", raw, raw_offset(START) + i * 8)[0] for i in range(COUNT)]
rows = []
for va in sorted(set(targets)):
    off = raw_offset(va)
    data = raw[off:off + 96]
    insns = []
    for insn in md.disasm(data, va):
        insns.append({"va": hex(insn.address), "bytes": insn.bytes.hex(), "mnemonic": insn.mnemonic, "op_str": insn.op_str})
        if insn.mnemonic in ("ret", "retf", "int3") or len(insns) >= 24:
            break
    rows.append({"target_va": hex(va), "occurrences": targets.count(va), "instructions": insns})
result = {"array_start": hex(START), "entry_count": COUNT, "unique_targets": len(rows), "rows": rows,
          "first_instruction_shapes": dict(Counter((r["instructions"][0]["mnemonic"] if r["instructions"] else "no_decode") for r in rows))}
OUT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
print(json.dumps({k: v for k, v in result.items() if k != "rows"}, indent=2))
for row in rows[:15]:
    print(row["target_va"], row["occurrences"], " | ".join(f"{x['mnemonic']} {x['op_str']}" for x in row["instructions"][:8]))
print("wrote", OUT)
