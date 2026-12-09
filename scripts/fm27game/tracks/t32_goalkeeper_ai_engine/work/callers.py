#!/usr/bin/env python3
"""Find all direct call sites of a target RVA inside game_plugin.dll.

Scans the .xtext/.text/.xcode sections for E8 rel32 whose destination equals the
target, and reports the enclosing function plus a little context.  Used to walk
up from the action-emitter / attribute-accessor leaves to the routines that
actually make goalkeeper decisions.
"""
from __future__ import annotations
import bisect, json, mmap, struct, sys
from pathlib import Path

DLL = Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll")


class Img:
    def __init__(self):
        self.f = open(DLL, "rb")
        self.mm = mmap.mmap(self.f.fileno(), 0, access=mmap.ACCESS_READ)
        e = struct.unpack_from("<I", self.mm, 0x3C)[0]
        nsec = struct.unpack_from("<H", self.mm, e + 6)[0]
        optsz = struct.unpack_from("<H", self.mm, e + 20)[0]
        opt = e + 24
        sh = opt + optsz
        self.secs = []
        for i in range(nsec):
            o = sh + i * 40
            name = self.mm[o:o + 8].rstrip(b"\0").decode("latin1")
            vsz, va, rsz, rp = struct.unpack_from("<IIII", self.mm, o + 8)
            self.secs.append((name, va, vsz, rsz, rp))
        exc_rva, exc_sz = struct.unpack_from("<II", self.mm, opt + 112 + 3 * 8)
        o = self.r2o(exc_rva)
        self.begs, self.ends = [], []
        for i in range(exc_sz // 12):
            b, en, _ = struct.unpack_from("<III", self.mm, o + i * 12)
            self.begs.append(b)
            self.ends.append(en)

    def r2o(self, rva):
        for name, va, vsz, rsz, rp in self.secs:
            if va <= rva < va + rsz:
                return rp + (rva - va)
        return None

    def func_of(self, rva):
        i = bisect.bisect_right(self.begs, rva) - 1
        if i >= 0 and self.begs[i] <= rva < self.ends[i]:
            return self.begs[i], self.ends[i]
        return None


def main():
    targets = [int(a, 16) for a in sys.argv[1:]] or [0x135BA0]
    img = Img()
    out = {}
    for t in targets:
        sites = []
        for sname, va, vsz, rsz, rp in img.secs:
            if sname not in (".xtext", ".text", ".xcode"):
                continue
            blob = img.mm[rp:rp + rsz]
            for k in range(len(blob) - 5):
                if blob[k] != 0xE8:
                    continue
                rel = struct.unpack_from("<i", blob, k + 1)[0]
                if (va + k + 5 + rel) & 0xFFFFFFFF != t:
                    continue
                site = va + k
                f = img.func_of(site)
                if f:
                    sites.append(dict(site=hex(site), func=hex(f[0]),
                                      size=hex(f[1] - f[0])))
        out[hex(t)] = dict(n=len(sites),
                           funcs=sorted({s["func"] for s in sites}),
                           sites=sites)
        print(f"{hex(t)}: {len(sites)} call sites in "
              f"{len(out[hex(t)]['funcs'])} functions")
        for s in sites[:30]:
            print(f"   {s['site']} in {s['func']} (sz {s['size']})")
    p = Path("<fm27game>/tracks/t32_goalkeeper_ai_engine/work/callers.json")
    p.write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
