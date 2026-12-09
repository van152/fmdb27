"""Find x64 RIP-relative code references to afe./fmf. literals in PE images."""
import json
from pathlib import Path

import capstone
import pefile

ROOT = Path(__file__).resolve().parents[1]
TARGETS = (ROOT / "input" / "editor.exe", ROOT / "input" / "fm.exe")
OUT = ROOT / "reports" / "editor_fmf"

results = {}
for exe in TARGETS:
    pe = pefile.PE(str(exe), fast_load=True)
    raw = exe.read_bytes()
    targets = {}
    for marker in (b"afe.", b"fmf."):
        pos = 0
        while True:
            pos = raw.find(marker, pos)
            if pos < 0:
                break
            sec = next((s for s in pe.sections if s.PointerToRawData <= pos < s.PointerToRawData + s.SizeOfRawData), None)
            if sec:
                ea = pe.OPTIONAL_HEADER.ImageBase + sec.VirtualAddress + pos - sec.PointerToRawData
                targets.setdefault(ea, []).append({"raw_offset": hex(pos), "text": marker.decode()})
            pos += 1
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    refs = []
    for section in pe.sections:
        if not section.Characteristics & 0x20000000 or not section.SizeOfRawData:
            continue
        data = pe.get_data(section.VirtualAddress, section.SizeOfRawData)
        start = pe.OPTIONAL_HEADER.ImageBase + section.VirtualAddress
        for ins in md.disasm(data, start):
            for op in ins.operands:
                target = None
                if op.type == capstone.x86_const.X86_OP_MEM and op.mem.base == capstone.x86_const.X86_REG_RIP:
                    target = ins.address + ins.size + op.mem.disp
                elif op.type == capstone.x86_const.X86_OP_IMM:
                    target = op.imm
                if target in targets:
                    refs.append({"ea": hex(ins.address), "target": hex(target), "strings": targets[target],
                                 "instruction": f"{ins.mnemonic} {ins.op_str}", "bytes": ins.bytes.hex()})
    results[exe.name] = {"image_base": hex(pe.OPTIONAL_HEADER.ImageBase), "strings":
                         [{"ea": hex(ea), **record} for ea, records in targets.items() for record in records],
                         "references": refs}
    print(f"{exe.name}: strings={sum(map(len, targets.values()))} code refs={len(refs)}")
    for ref in refs:
        print(ref)
OUT.mkdir(parents=True, exist_ok=True)
(OUT / "code_refs.json").write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
