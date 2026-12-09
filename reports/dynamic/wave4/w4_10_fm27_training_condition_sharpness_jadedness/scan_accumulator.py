#!/usr/bin/env python3
"""Scan game_plugin.dll for x64 instructions referencing player+0x1F4..0x1FC,
+0x258/0x25A/0x25C (condition block). Cluster by .pdata function boundaries.
Read-only static analysis; no DRM/protected sections touched."""
import pefile, struct, json
from capstone import *
from capstone.x86 import *

DLL = os.environ.get("FM_DYNAMIC_ROOT", ".") + "/" + "bin" + "/" + "game_plugin.dll"
OUT = os.environ.get("FM_WORK_ROOT", ".") + "/" + "pmp2b" + "/" + "fm_dynamic" + "/" + "wave4" + "/" + "w4_10_fm27_training_condition_sharpness_jadedness"
OUT = os.environ.get("FM_DYNAMIC_ROOT", ".") + "/" + "wave4" + "/" + "w4_10_fm27_training_condition_sharpness_jadedness"

pe = pefile.PE(DLL, fast_load=True)
IB = pe.OPTIONAL_HEADER.ImageBase
code_sections = []
for s in pe.sections:
    n = s.Name.decode('utf-8','replace').rstrip('\x00')
    if n in ('.xtext', '.text', '.text1', '.xcode'):
        code_sections.append((n, s.VirtualAddress, s.Misc_VirtualSize, s.PointerToRawData, s.SizeOfRawData))

# function ranges from .pdata
funcs = []
pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY['IMAGE_DIRECTORY_ENTRY_EXCEPTION']])
if hasattr(pe, 'DIRECTORY_ENTRY_EXCEPTION'):
    for e in pe.DIRECTORY_ENTRY_EXCEPTION:
        try:
            b = e.struct.BeginAddress; en = e.struct.EndAddress
            if en > b and en - b < 0x100000:
                funcs.append((b, en, e.struct.UnwindData))
        except Exception: pass
funcs.sort()
import bisect
import os
fstarts = [f[0] for f in funcs]
def func_of(rva):
    i = bisect.bisect_right(fstarts, rva) - 1
    if i >= 0 and rva < funcs[i][1]:
        return funcs[i][0]
    return None

md = Cs(CS_ARCH_X86, CS_MODE_64); md.detail = True

TARGETS = set(range(0x1F4, 0x1FD)) | {0x258, 0x25A, 0x25C, 0x1F3, 0x1FE}
ACC = set(range(0x1F4, 0x1FD))

# instruction hits: (rva, target_d, mnemonic, op_str, base_reg, bytes)
hits = []
for name, vaddr, vsize, praw, rsize in code_sections:
    data = pe.__data__[praw:praw+rsize]
    for d in sorted(TARGETS):
        pat = struct.pack('<I', d)
        start = 0
        while True:
            idx = data.find(pat, start)
            if idx < 0: break
            start = idx + 1
            found = None
            for back in range(0, 12):
                s = idx - back
                if s < 0: continue
                try:
                    ins = next(md.disasm(data[s:s+16], IB + vaddr + s))
                except StopIteration:
                    continue
                if ins.address + ins.size <= IB + vaddr + idx + 4:
                    for op in ins.operands:
                        if op.type == X86_OP_MEM and op.mem.disp == d and op.mem.base != 0:
                            found = (ins, s); break
                if found: break
            if found:
                ins, s = found
                rva = ins.address - IB
                # skip stack frames, rip-rel and misaligned adc/sbb artifacts
                opstr = ins.op_str
                basename = ins.reg_name(ins.operands[0].mem.base) if ins.operands and ins.operands[0].type==X86_OP_MEM else ''
                if basename in ('rsp','rip','ebp','sp'): continue
                if ins.mnemonic in ('adc','sbb') and basename in ('rax','rcx','rdx','rbx','rsi','rdi','rbp','r8','r9','r10','r11'):
                    # disp 0x1F4 with adc dword is almost always misaligned artifact; keep only byte-width
                    if 'byte ptr' not in opstr: continue
                hits.append((rva, d, ins.mnemonic, opstr, basename, ins.bytes.hex()))

# dedupe
hits = sorted(set(hits))
# cluster by function
byfunc = {}
for rva, d, mn, op, base, hx in hits:
    f = func_of(rva)
    byfunc.setdefault(f, []).append((rva, d, mn, op, base, hx))

# rank functions by number of distinct accumulator offsets touched (base not rsp)
rank = []
for f, hs in byfunc.items():
    acc_off = sorted(set(d for (rva,d,mn,op,b,hx) in hs if d in ACC))
    if len(acc_off) >= 2 or any(d in (0x258,0x25A,0x25C) for (rva,d,*_) in hs):
        rank.append((len(acc_off), f, acc_off, hs))
rank.sort(key=lambda x: (-x[0], (x[1] if x[1] is not None else -1)))

out = []
for nacc, f, accoffs, hs in rank[:60]:
    out.append({
        "func_rva": hex(f) if f is not None else "none",
        "n_acc_offsets": nacc,
        "acc_offsets": [hex(x) for x in accoffs],
        "n_hits": len(hs),
        "instructions": [
            {"rva": hex(rva), "disp": hex(d), "mn": mn, "op": op, "base": b, "bytes": hx}
            for (rva,d,mn,op,b,hx) in sorted(hs)
        ],
    })

with open(OUT + r"\accumulator_funcs.json", "w", encoding="utf-8") as f:
    json.dump({"n_funcs_total": len(funcs), "n_hits": len(hits), "functions": out}, f, indent=1)

print("funcs", len(funcs), "hits", len(hits))
for e in out[:35]:
    print(f"FUNC {e['func_rva']:>12s} acc={e['n_acc_offsets']} offs={','.join(e['acc_offsets'])} hits={e['n_hits']}")
    for i in e['instructions'][:12]:
        print(f"    {i['rva']:>10s} {i['mn']:8s} {i['op'][:66]}")
