#!/usr/bin/env python3
"""Find code sites using a given disp32 offset (e.g. player-attribute base 0x15F)
in a ModRM memory operand, grouped by containing function."""
from __future__ import annotations

import bisect
import json
import mmap
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

DLL = Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll")
CODE = [".xtext", ".text", ".tls$", ".text1"]


def load(mm):
    e = struct.unpack_from("<I", mm, 0x3C)[0]
    nsec = struct.unpack_from("<H", mm, e + 6)[0]
    optsz = struct.unpack_from("<H", mm, e + 20)[0]
    opt = e + 24
    ib = struct.unpack_from("<Q", mm, opt + 24)[0]
    exc_rva, exc_sz = struct.unpack_from("<II", mm, opt + 112 + 3 * 8)
    sh = opt + optsz
    secs = {}
    for i in range(nsec):
        o = sh + i * 40
        name = mm[o:o + 8].rstrip(b"\0").decode("latin1")
        vsz, va, rsz, rp = struct.unpack_from("<IIII", mm, o + 8)
        secs[name] = dict(va=va, rp=rp, rsz=rsz)
    return ib, exc_rva, exc_sz, secs


def main():
    offs = [int(x, 0) for x in sys.argv[1:]] or [0x15F, 0x150, 0x264]
    f = open(DLL, "rb")
    mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
    ib, exc_rva, exc_sz, secs = load(mm)
    # pdata
    psec = None
    for n, s in secs.items():
        if s["va"] <= exc_rva < s["va"] + s["rsz"]:
            psec = s
    n = exc_sz // 12
    pd = np.frombuffer(mm, dtype="<u4", count=n * 3,
                       offset=psec["rp"] + (exc_rva - psec["va"])).reshape(-1, 3)
    begs = pd[:, 0].copy()
    ends = pd[:, 1].copy()

    def find_func(rva):
        i = bisect.bisect_right(begs, rva) - 1
        if i >= 0 and begs[i] <= rva < ends[i]:
            return int(begs[i]), int(ends[i])
        return None

    results = {}
    for name in CODE:
        s = secs[name]
        buf = np.frombuffer(mm, dtype=np.uint8, count=s["rsz"], offset=s["rp"])
        for target in offs:
            pat = struct.pack("<I", target)
            hits = []
            pos = 0
            b = mm[s["rp"]:s["rp"] + s["rsz"]]
            while True:
                pos = b.find(pat, pos)
                if pos < 0:
                    break
                if pos >= 1:
                    modrm = b[pos - 1]
                    if (modrm & 0xC0) == 0x80 and (modrm & 0x07) != 4:
                        rva = s["va"] + pos - 1
                        fn = find_func(rva)
                        hits.append((rva, fn[0] if fn else None))
                pos += 1
            results[(name, target)] = hits
            print(f"{name} disp32=0x{target:X}: {len(hits)} sites", flush=True)

    # aggregate by function
    byfunc = defaultdict(lambda: defaultdict(int))
    for (name, target), hits in results.items():
        for rva, fn in hits:
            byfunc[fn][target] += 1
    print("\n=== functions with most sites ===")
    rows = []
    for fn, d in byfunc.items():
        rows.append((sum(d.values()), fn, d))
    rows.sort(key=lambda x: -x[0])
    for tot, fn, d in rows[:80]:
        print(f"  func={hex(fn) if fn else None} total={tot} { {hex(k): v for k, v in d.items()} }")
    Path(__file__).with_name("disp_scan.json").write_text(
        json.dumps({f"{k[0]}|0x{k[1]:X}": [(hex(r), hex(fn) if fn else None)
                                           for r, fn in v]
                    for k, v in results.items()}, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
