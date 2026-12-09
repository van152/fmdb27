#!/usr/bin/env python3
"""Annotate the three T27 regions (addresses are RVAs): resolve RIP-relative data refs, list calls, extract constants."""
from __future__ import annotations

import struct
import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_64
from capstone.x86 import X86_REG_RIP as CS_X86_REG_RIP

DLL = r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll"

REGIONS = {
    "rating": (0x1C5CA0, 0x1C60D7),
    "xg": (0x348B00, 0x349815),
    "momentum": (0x34B0E0, 0x34D3F8),
}

pe = pefile.PE(DLL)
IMAGEBASE = pe.OPTIONAL_HEADER.ImageBase
SIZEOFIMAGE = pe.OPTIONAL_HEADER.SizeOfImage


def section_of(rva):
    for s in pe.sections:
        vsize = max(s.Misc_VirtualSize, s.SizeOfRawData)
        if s.VirtualAddress <= rva < s.VirtualAddress + vsize:
            return s.Name.rstrip(b"\x00").decode()
    return "?"


def read_rva(rva, n):
    off = None
    for s in pe.sections:
        vsize = max(s.Misc_VirtualSize, s.SizeOfRawData)
        if s.VirtualAddress <= rva < s.VirtualAddress + vsize:
            off = s.PointerToRawData + (rva - s.VirtualAddress)
            n = min(n, s.VirtualAddress + vsize - rva)  # don't read past section
            break
    if off is None:
        return None
    with open(DLL, "rb") as f:
        f.seek(off)
        return f.read(n)


def interpret(rva, n=8):
    data = read_rva(rva, n)
    if not data:
        return f"<unreadable @{rva:#x}>"
    sec = section_of(rva)
    lines = [f"  data@{rva:#x}[{sec}] len={len(data)}: {data.hex()}"]
    if len(data) >= 8:
        f64 = struct.unpack_from("<d", data, 0)[0]
        lines.append(f"  f64={f64!r}")
        u64 = struct.unpack_from("<Q", data, 0)[0]
        lines.append(f"  u64={u64:#x}")
        if IMAGEBASE <= u64 < IMAGEBASE + SIZEOFIMAGE:
            lines.append(f"    -> ptr VA={u64:#x} RVA={u64 - IMAGEBASE:#x} [{section_of(u64 - IMAGEBASE)}]")
    if len(data) >= 4:
        f32 = struct.unpack_from("<f", data, 0)[0]
        lines.append(f"  f32={f32!r}")
        u32 = struct.unpack_from("<I", data, 0)[0]
        lines.append(f"  u32={u32:#x} ({u32})")
    # printable string
    try:
        txt = data.decode("ascii")
        if len(txt) >= 3 and all(32 <= c < 127 for c in txt):
            lines.append(f'  ascii="{txt}"')
    except Exception:
        pass
    return "\n".join(lines)


md = Cs(CS_ARCH_X86, CS_MODE_64)
md.detail = True

for name, (start, end) in REGIONS.items():
    size = end - start
    data = pe.get_data(start, size)
    print(f"\n########## {name.upper()} {start:#x}-{end:#x} size={size:#x} ##########")
    for insn in md.disasm(data, start):
        line = f"{insn.address:#09x}: {insn.mnemonic:7} {insn.op_str}"
        anns = []
        if insn.mnemonic == "call":
            op = insn.op_str
            if op.startswith("0x"):
                tgt = int(op, 0)
                anns.append(f"CALL->{tgt:#x} [{section_of(tgt)}]")
            else:
                anns.append(f"CALL indirect [{op}]")
        for op in insn.operands:
            mem = getattr(op, "mem", None)
            if mem is not None and mem.base == CS_X86_REG_RIP:
                target = insn.address + insn.size + mem.disp
                anns.append(f"RIP->{target:#x} [{section_of(target)}]")
                anns.append(interpret(target, 8).replace("\n", " | "))
        if anns:
            line += "   | " + " || ".join(anns)
        print(line)
