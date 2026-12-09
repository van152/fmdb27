#!/usr/bin/env python3
"""T26: context around TEAM_PICKING_STYLE string pointer (0x50ab468) and its code readers."""
import struct, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from t25_re_toolkit import PluginToolkit

tk = PluginToolkit()
base = tk.image_base

def u64(off):
    return struct.unpack_from("<Q", tk.mm, off)[0]

def u32(off):
    return struct.unpack_from("<I", tk.mm, off)[0]

# Dump region around string table 0x50aae00 .. 0x50ab500 as qwords
print("=== qword dump 0x50aae00 .. 0x50ab500 ===")
off = 0x50aae00
end = 0x50ab500
while off < end:
    q = u64(off)
    # try interpret as pointer to readable string
    note = ""
    if base <= q < base + tk.size_of_image:
        # read up to 64 bytes at q, check printable
        raw = tk.read_rva(q - base, 64)
        nul = raw.find(b"\x00")
        if nul > 0 and all(32 <= b < 127 for b in raw[:nul]):
            note = f"  -> str '{raw[:nul].decode('latin1')}'"
    print(f"0x{off:08X}: 0x{q:016X}{note}")
    off += 8

print("\n=== xref-data readers of pointer 0x50ab468 ===")
hits = tk.xref_data(0x50AB468, limit=40)
for h in hits:
    print(h)

tk.close()
