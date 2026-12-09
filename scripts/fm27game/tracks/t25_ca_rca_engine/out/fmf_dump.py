#!/usr/bin/env python3
"""Decompress FM27 .fmf (header + zstd payload) and search for keys."""
import sys, struct, io, re
from pathlib import Path
import zstandard as zstd

def load(p):
    d = Path(p).read_bytes()
    # header: 'fm f.'? first bytes 02 01 'fmf' '.' then u64 size ...
    i = d.find(b'\x28\xb5\x2f\xfd')
    if i < 0:
        return d, None
    dctx = zstd.ZstdDecompressor()
    out = dctx.decompressobj().decompress(d[i:])
    return out, i

if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "search":
        kws = [k.encode() for k in sys.argv[2].split(",")]
        for p in sys.argv[3:]:
            try:
                raw, off = load(p)
            except Exception as ex:
                print(f"!! {p}: {ex}"); continue
            print(f"=== {p}  raw={len(raw)}  zstd_at={off}")
            for k in kws:
                idxs = [m.start() for m in re.finditer(re.escape(k), raw, re.I)]
                if idxs:
                    print(f"   {k.decode()}: {len(idxs)} hits @ {idxs[:12]}")
                    for i in idxs[:3]:
                        print("      ctx:", raw[max(0,i-90):i+110])
    elif mode == "strings":
        p = sys.argv[2]; lo = int(sys.argv[3],0) if len(sys.argv)>3 else 0
        hi = int(sys.argv[4],0) if len(sys.argv)>4 else 1<<30
        raw, off = load(p)
        pat = re.compile(rb'[ -~]{3,160}')
        for m in pat.finditer(raw[lo:hi]):
            print(f"0x{lo+m.start():08X}  {m.group().decode('latin1')}")
    elif mode == "save":
        p = sys.argv[2]; outp = sys.argv[3]
        raw, off = load(p)
        Path(outp).write_bytes(raw)
        print(f"wrote {outp} {len(raw)} bytes (zstd at {off})")
