from __future__ import annotations
import json
import struct
from collections import Counter
from pathlib import Path

import capstone
import pefile

ROOT = Path(__file__).resolve().parents[1]
PE_PATH = ROOT / "input" / "editor.exe"
OUT = ROOT / "tmp_b52" / "debug_runs_disasm.json"
TABLES = [("debug96", 0x1417D6DD0, 96), ("debug762", 0x141943E40, 762)]
pe = pefile.PE(str(PE_PATH), fast_load=True)
raw = PE_PATH.read_bytes()
base = pe.OPTIONAL_HEADER.ImageBase
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
md.detail = True

def section_for(va):
    rva = va - base
    for sec in pe.sections:
        if sec.VirtualAddress <= rva < sec.VirtualAddress + max(sec.Misc_VirtualSize, sec.SizeOfRawData):
            return sec.Name.rstrip(b"\x00").decode(errors="replace")
    return None

out = []
for name, start, count in TABLES:
    off = pe.get_offset_from_rva(start - base)
    targets = [struct.unpack_from("<Q", raw, off + 8*i)[0] for i in range(count)]
    unique = sorted(set(targets))
    rows = []
    for va in unique:
        target_off = pe.get_offset_from_rva(va - base)
        insns=[]
        for insn in md.disasm(raw[target_off:target_off+96],va):
            insns.append({"va":hex(insn.address),"bytes":insn.bytes.hex(),"mnemonic":insn.mnemonic,"op_str":insn.op_str})
            if insn.mnemonic in ("ret","retf","int3","jmp") or len(insns)>=16:break
        tail=None
        for i in insns:
            if i['mnemonic']=='jmp' and i['op_str'].startswith('0x'):
                tail=int(i['op_str'],16);break
        rows.append({"target_va":hex(va),"occurrences":targets.count(va),"target_section":section_for(va),
                     "instructions":insns,"first_instruction":insns[0]['mnemonic'] if insns else 'no_decode',
                     "tail_jump_target_va":hex(tail) if tail is not None else None,
                     "tail_jump_section":section_for(tail) if tail is not None else None})
    out.append({"name":name,"start_va":hex(start),"count":count,"unique_targets":len(unique),
                "first_instruction_shapes":dict(Counter(r['first_instruction'] for r in rows)),
                "tail_jump_wrappers":sum(r['tail_jump_target_va'] is not None for r in rows),
                "unique_tail_jump_targets":len({r['tail_jump_target_va'] for r in rows if r['tail_jump_target_va']}),
                "tail_jump_sections":dict(Counter(r['tail_jump_section'] for r in rows if r['tail_jump_target_va'])),
                "rows":rows})
OUT.write_text(json.dumps(out,indent=2)+"\n",encoding='utf-8')
for r in out:
 print(r['name'],{k:v for k,v in r.items() if k!='rows'})
 print('examples',[(x['target_va'],x['first_instruction'],x['tail_jump_target_va'],x['tail_jump_section']) for x in r['rows'][:15]])
print('wrote',OUT)
