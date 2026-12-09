#!/usr/bin/env python3
"""Locate every instruction in game_plugin.dll that dereferences a GK attribute
byte offset from a register, using a raw disp32 byte-pattern scan.

For each hit we record the containing function (from the PE exception table),
the mnemonic, and the register, so we can rank candidate decision routines by
how many distinct GK attributes they touch and whether they do float math.
"""
from __future__ import annotations
import bisect, json, mmap, struct
from collections import defaultdict
from pathlib import Path
import capstone

DLL = Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll")

ATTRS = {
    0x167: "penalty_taking", 0x16A: "handling", 0x16B: "aerial_reach",
    0x16C: "command_of_area", 0x16D: "communication", 0x16E: "kicking",
    0x16F: "throwing", 0x170: "anticipation", 0x171: "decisions",
    0x172: "one_on_ones", 0x173: "positioning", 0x174: "reflexes",
    0x175: "first_touch", 0x176: "technique", 0x179: "flair",
    0x17C: "work_rate", 0x17D: "long_throws", 0x17E: "eccentricity",
    0x17F: "rushing_out", 0x180: "punching", 0x181: "acceleration",
    0x182: "free_kicks", 0x183: "strength", 0x185: "pace",
}
GK_SPECIFIC = {0x16A, 0x16B, 0x16C, 0x16D, 0x16E, 0x16F, 0x172, 0x174, 0x17E, 0x17F, 0x180}


class Img:
    def __init__(self):
        self.f = open(DLL, "rb")
        self.mm = mmap.mmap(self.f.fileno(), 0, access=mmap.ACCESS_READ)
        e = struct.unpack_from("<I", self.mm, 0x3C)[0]
        nsec = struct.unpack_from("<H", self.mm, e + 6)[0]
        optsz = struct.unpack_from("<H", self.mm, e + 20)[0]
        opt = e + 24
        self.base = struct.unpack_from("<Q", self.mm, opt + 24)[0]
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

    def read(self, rva, n):
        o = self.r2o(rva)
        return b"" if o is None else self.mm[o:o + n]

    def func_of(self, rva):
        i = bisect.bisect_right(self.begs, rva) - 1
        if i >= 0 and self.begs[i] <= rva < self.ends[i]:
            return self.begs[i], self.ends[i]
        return None


def main():
    img = Img()
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    hits = defaultdict(lambda: defaultdict(list))
    for off in ATTRS:
        pat = struct.pack("<I", off)
        for sname, va, vsz, rsz, rp in img.secs:
            if sname not in (".xtext", ".text", ".xcode"):
                continue
            blob = img.mm[rp:rp + rsz]
            pos = 0
            while True:
                k = blob.find(pat, pos)
                if k < 0:
                    break
                pos = k + 1
                # instruction must start at k-2 (modrm) for [reg+disp32]
                for back in (2, 3):
                    st = k - back
                    if st < 0:
                        continue
                    m = blob[st]
                    if m & 0xC7 != 0x80:  # mod=10, SIB absent
                        continue
                    rva = va + st
                    f = img.func_of(rva)
                    if not f:
                        continue
                    code = img.read(rva, 16)
                    ins = next(md.disasm(code, rva), None)
                    if ins is None or ins.size != back + 4:
                        continue
                    hits[f[0]][ATTRS[off]].append(ins.address)
    rows = []
    for fs, d in hits.items():
        gk = {ATTRS[o] for o in GK_SPECIFIC} & set(d)
        rows.append(dict(func=hex(fs), size=hex(img.func_of(fs)[1] - fs),
                         n_gk=len(gk), gk=sorted(gk),
                         n_attr=len(d), attrs=sorted(d)))
    rows.sort(key=lambda r: (-r["n_gk"], -r["n_attr"]))
    out = Path("<fm27game>/tracks/t32_goalkeeper_ai_engine/work/attr_read_funcs.json")
    out.write_text(json.dumps(rows, indent=1), encoding="utf-8")
    for r in rows[:40]:
        print(f"{r['func']} sz={r['size']:>6s} gk={r['n_gk']:2d} attr={r['n_attr']:2d} {','.join(r['gk'])}")


if __name__ == "__main__":
    main()
