"""Scan editor.exe for references into the enum-table blob (read-only analysis)."""
import struct, sys, json
import numpy as np
import capstone
from pathlib import Path

DATA = open(Path(__file__).resolve().parents[1] / 'input/editor.exe', 'rb').read()
BASE = 0x140000000
PE = struct.unpack_from('<I', DATA, 0x3c)[0]
NSEC = struct.unpack_from('<H', DATA, PE+6)[0]
OPT = struct.unpack_from('<H', DATA, PE+20)[0]
SECOFF = PE + 24 + OPT
SECS = []
for i in range(NSEC):
    name = DATA[SECOFF+i*40:SECOFF+i*40+8].rstrip(b'\0').decode()
    vs, va, rs, ra = struct.unpack_from('<IIII', DATA, SECOFF+i*40+8)
    SECS.append((name, va, vs, ra, rs))

def off2va(off):
    for name, va, vs, ra, rs in SECS:
        if ra <= off < ra+rs:
            return BASE + va + (off - ra)
    return None

def va2off(v):
    rva = v - BASE
    for name, va, vs, ra, rs in SECS:
        if va <= rva < va+max(vs, rs):
            o = ra + (rva - va)
            if o < len(DATA):
                return o
    return None

def cstr(off, maxn=200):
    if off is None: return None
    e = DATA.find(b'\0', off, off+maxn)
    if e < 0: return None
    s = DATA[off:e]
    try:
        t = s.decode('utf-8')
    except UnicodeDecodeError:
        return None
    return t if all(31 < c < 127 for c in s[:24]) or len(s)==0 else None

def scan_refs(target_vas, lo=0x600, hi=0x1758600):
    """find 4-byte rip-relative displacements resolving to target_vas (allow trailing 0..8)."""
    hits = {}
    tv = np.array(sorted(target_vas), dtype=np.int64)
    chunk = 8*1024*1024
    for start in range(lo, hi, chunk):
        end = min(start+chunk, hi)
        for align in range(4):
            count = (end - start - align)//4
            if count <= 0: continue
            vals = np.frombuffer(DATA, dtype='<i4', count=count, offset=start+align)
            pos = np.arange(count, dtype=np.int64)*4 + start + align
            # rip-relative: next-insn va = pos + 4 (as file offset mapped); resolved = disp + next_va
            next_va = pos + 4 + (BASE + 0x1000 - 0x600)  # rdata mapping: va = off + (BASE+0x1000-0x600)
            resolved = vals.astype(np.int64) + next_va
            hitmask = np.zeros(count, dtype=bool)
            for t in range(0, 9):
                hitmask |= np.isin(resolved + t, tv)
            idx = np.flatnonzero(hitmask)
            for i in idx:
                disp_off = int(pos[i])
                resolved_va = int(resolved[i])
                for t in range(0, 9):
                    if resolved_va + t in target_vas:
                        hits.setdefault(disp_off, (resolved_va + t, t))
    return hits

def disasm_around(off, back=64, fwd=64):
    va = off2va(off)
    if va is None: return []
    start = va - back
    code = DATA[off-back:off+fwd]
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = False
    out = []
    for insn in md.disasm(code, start):
        if insn.address >= va + fwd: break
        out.append('%016x  %-24s %s %s' % (insn.address, insn.bytes.hex(), insn.mnemonic, insn.op_str))
    return out

if __name__ == '__main__':
    blob_lo, blob_hi = 0x1867600, 0x1868400   # file offsets of enum-table blob region of interest
    tvas = set()
    for off in range(blob_lo, blob_hi, 16):
        v = off2va(off)
        if v: tvas.add(v)
    hits = scan_refs(tvas)
    print(len(hits), 'displacement hits')
    for disp_off, (tv, trail) in sorted(hits.items()):
        print('='*90)
        print('disp@', hex(disp_off), 'target', hex(tv), 'trail', trail, 'str', repr(cstr(va2off(tv))))
        for ln in disasm_around(disp_off):
            print('   ', ln)
