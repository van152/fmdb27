"""Scan .sdata/.xdata for consecutive i16 [min,max] pairs (negative PA mapping table candidates)."""
import struct, mmap
from pathlib import Path

DLL = Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll")
f = open(DLL, "rb")
mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)

e_lfanew = struct.unpack_from("<I", mm, 0x3C)[0]
nsec = struct.unpack_from("<H", mm, e_lfanew + 6)[0]
optsz = struct.unpack_from("<H", mm, e_lfanew + 20)[0]
opt = e_lfanew + 24
image_base = struct.unpack_from("<Q", mm, opt + 24)[0]
sh = opt + optsz
secs = []
for i in range(nsec):
    o = sh + i * 40
    name = mm[o:o+8].rstrip(b"\0").decode("latin1")
    vsz, va, rsz, rp = struct.unpack_from("<IIII", mm, o + 8)
    chars = struct.unpack_from("<I", mm, o + 36)[0]
    secs.append(dict(name=name, va=va, vsz=vsz, rsz=rsz, rp=rp, chars=chars))

def rva2off(rva):
    for s in secs:
        if s["va"] <= rva < s["va"] + s["rsz"]:
            return s["rp"] + (rva - s["va"])
    return None

def read_rva(rva, size):
    off = rva2off(rva)
    return mm[off:off+size] if off is not None else b""

# --- dump around candidate 0x4C59ABA ---
def hexdump(rva, n):
    raw = read_rva(rva, n)
    out = []
    for i in range(0, len(raw), 16):
        chunk = raw[i:i+16]
        hexs = " ".join(f"{b:02X}" for b in chunk)
        asc = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
        out.append(f"0x{rva+i:08X}: {hexs:<48s} {asc}")
    return "\n".join(out)

print("=== around 0x4C59ABA ===")
print(hexdump(0x4C59ABA, 256))

# --- scan for runs of consecutive i16 pairs (min,max) with 1<=min<max<=220 ---
def scan_section(name, va_begin, va_end, min_run=4):
    rp_begin = rva2off(va_begin)
    if rp_begin is None:
        return
    size = va_end - va_begin
    buf = mm[rp_begin:rp_begin+size]
    n = len(buf) // 2
    vals = struct.unpack(f"<{n}h", buf[:n*2])
    runs = []
    start = None
    for i in range(n - 1):
        a, b = vals[i], vals[i+1]
        ok = 1 <= a < b <= 220
        if ok and start is None:
            start = i
        elif not ok and start is not None:
            if i - start >= min_run:
                runs.append((start, i - 1))
            start = None
    if start is not None and n - 1 - start >= min_run:
        runs.append((start, n - 1))
    print(f"\n=== {name} (va 0x{va_begin:08X}-0x{va_end:08X}) runs>={min_run} ===")
    for s, e in runs[:40]:
        pairs = [(vals[i], vals[i+1]) for i in range(s, e+1, 2) if i+1 <= e]
        # only report if pairs look like (min,max)
        if all(p[0] < p[1] for p in pairs):
            first_rva = va_begin + s*2
            print(f"  run idx[{s}..{e}] rva 0x{first_rva:08X}+ len={len(pairs)} pairs={pairs[:8]}{'...' if len(pairs)>8 else ''}")

# .xdata and .sdata hold constants/globals
for s in secs:
    if s["name"] in (".xdata", ".sdata") and s["rsz"] > 0:
        scan_section(s["name"], s["va"], s["va"] + s["rsz"], min_run=4)

mm.close(); f.close()
