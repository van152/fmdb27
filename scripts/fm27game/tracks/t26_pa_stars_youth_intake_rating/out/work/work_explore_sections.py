"""Explore game_plugin.dll sections & search candidate constant tables (read-only mmap)."""
import struct, mmap, sys
from pathlib import Path

DLL = Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll")
f = open(DLL, "rb")
mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)

e_lfanew = struct.unpack_from("<I", mm, 0x3C)[0]
nsec = struct.unpack_from("<H", mm, e_lfanew + 6)[0]
optsz = struct.unpack_from("<H", mm, e_lfanew + 20)[0]
opt = e_lfanew + 24
image_base = struct.unpack_from("<Q", mm, opt + 24)[0]
size_of_image = struct.unpack_from("<I", mm, opt + 56)[0]
entry = struct.unpack_from("<Q", mm, opt + 16)[0]
print(f"image_base=0x{image_base:016X} size_of_image=0x{size_of_image:X} entry=0x{entry:X} nsec={nsec}")

sh = opt + optsz
secs = []
for i in range(nsec):
    o = sh + i * 40
    name = mm[o:o+8].rstrip(b"\0").decode("latin1")
    vsz, va, rsz, rp = struct.unpack_from("<IIII", mm, o + 8)
    chars = struct.unpack_from("<I", mm, o + 36)[0]
    secs.append(dict(name=name, va=va, vsz=vsz, rsz=rsz, rp=rp, chars=chars))
    exec_flag = "X" if chars & 0x20000000 else "-"
    writable = "W" if chars & 0x80000000 else "-"
    print(f"[{i:2d}] {name:16s} va=0x{va:08X} vsz=0x{vsz:X} rsz=0x{rsz:X} rp=0x{rp:06X} chars=0x{chars:08X} {exec_flag}{writable}")

def rva2off(rva):
    for s in secs:
        if s["va"] <= rva < s["va"] + s["rsz"]:
            return s["rp"] + (rva - s["va"])
    return None

def read_rva(rva, size):
    off = rva2off(rva)
    if off is None:
        return b""
    return mm[off:off+size]

# Search known negative-PA mapping entries as i16 pairs [min,max] little-endian
patterns = {
    b"\xAA\x00\xC8\x00": "[170,200] (-10)",
    b"\x96\x00\xB4\x00": "[150,180] (-9)",
    b"\xA0\x00\xBE\x00": "[160,190] (-95?)",
    b"\xC8\x00\x00\x00": "i32 200",
}
print("\n--- search i16-pair table entries ---")
for pat, label in patterns.items():
    offs = []
    pos = mm.find(pat)
    while pos != -1 and len(offs) < 20:
        rva = None
        # find which section
        for s in secs:
            if s["rp"] <= pos < s["rp"] + s["rsz"]:
                rva = s["va"] + (pos - s["rp"])
                break
        offs.append((pos, hex(rva) if rva is not None else None))
        pos = mm.find(pat, pos + 1)
    print(f"{label}: {pat.hex()} -> {offs}")

mm.close(); f.close()
