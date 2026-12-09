#!/usr/bin/env python3
"""Scan game_plugin.dll .xtext for precise WRITE instructions to current_date (0x58268E0) via [rip+disp32]."""
import struct, json, sys
from pathlib import Path

DLL = Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll")
TARGET = 0x58268E0

data = DLL.read_bytes()
e_lfanew = struct.unpack_from("<I", data, 0x3C)[0]
nsec = struct.unpack_from("<H", data, e_lfanew + 6)[0]
optsz = struct.unpack_from("<H", data, e_lfanew + 20)[0]
opt = e_lfanew + 24
image_base = struct.unpack_from("<Q", data, opt + 24)[0]
size_of_image = struct.unpack_from("<I", data, opt + 56)[0]
sh = opt + optsz
secs = []
for i in range(nsec):
    o = sh + i * 40
    name = data[o:o+8].rstrip(b"\0").decode("latin1")
    vsz, va, rsz, rp = struct.unpack_from("<IIII", data, o + 8)
    chars = struct.unpack_from("<I", data, o + 36)[0]
    secs.append(dict(name=name, va=va, vsz=vsz, rp=rp, rsz=rsz, chars=chars))
xtext = next(s for s in secs if s["name"] == ".xtext")
buf = data[xtext["rp"]:xtext["rp"]+xtext["rsz"]]
base = xtext["va"]
n = len(buf)

PREFIXES = set(b"\x48\x49\x4A\x4B\x4C\x4D\x4E\x4F\x66\x67\xF0\xF2\xF3")

def read_i32(off):
    return struct.unpack_from("<i", buf, off)[0]

# (opcode, modrm, length, disp_off, label)
WRITE_PATTERNS = [
    (0x83, 0x05, 6, 2, "ADD [rip+disp32], imm8"),
    (0x81, 0x05, 10, 2, "ADD [rip+disp32], imm32"),
    (0x01, 0x05, 6, 2, "ADD [rip+disp32], eax"),
    (0x29, 0x05, 6, 2, "SUB [rip+disp32], eax"),
    (0x89, 0x05, 6, 2, "MOV [rip+disp32], eax"),
    (0xC7, 0x05, 10, 2, "MOV [rip+disp32], imm32"),
    (0xFF, 0x05, 6, 2, "INC/DEC [rip+disp32] (group5 /reg)"),
    (0xFE, 0x05, 6, 2, "INC/DEC byte [rip+disp32]"),
]

hits = []
i = 0
while i < n - 10:
    off = i
    # strip prefixes
    while off < n and buf[off] in PREFIXES:
        off += 1
    if off >= n - 2:
        i += 1; continue
    op = buf[off]
    modrm = buf[off+1]
    matched = None
    for (opc, mm, L, disp_off, label) in WRITE_PATTERNS:
        if op == opc and (modrm & 0xFC) == (mm & 0xFC):
            # mod=00 (modrm>>6==0) and rm=101 -> (modrm & 0xC7)==0x05
            if (modrm & 0xC7) == 0x05:
                total_L = (off - i) + L
                disp = read_i32(off + disp_off)
                if base + off + total_L + disp == TARGET:
                    matched = label
                    ins_len = total_L
                    site = base + off
                    break
    if matched:
        hits.append({"site": hex(site), "rva": hex(site - image_base), "insn": matched, "len": ins_len, "prefix_len": off - i})
        i = off + ins_len
    else:
        i += 1

print(f"Scanned .xtext size=0x{n:X} base=0x{base:X}")
print(f"WRITE hits to current_date(0x58268E0): {len(hits)}")
for h in hits:
    print(h)

# group by function via pdata-ish: just print sites; we'll disasm per func next
json.dump(hits, open("<fm27game>/work/date_write_sites.json", "w"), indent=2)
