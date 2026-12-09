#!/usr/bin/env python3
"""Find call sites to the action-emitter 0x00135BA0 that pass a goalkeeper or
keeper-related action id, and report the enclosing function plus any player
attribute offsets that same function reads.

Action ids of interest come from decode_action_enum_full.py:
  0x13 GK_SAVE_CATCH      0x14 GK_SAVE_CATCH_DIVE
  0x15 GK_SAVE_PARRY      0x16 GK_SAVE_PARRY_DIVE
  0x19 GK_SAVE_BEATEN     0x07 KICK_KEEPER_FROM_HANDS
  0x08 HOLD_UP_BALL       0x0D PICKING_UP_BALL
"""
from __future__ import annotations
import bisect, json, mmap, struct
from collections import defaultdict
from pathlib import Path
import capstone

DLL = Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll")
EMIT = 0x135BA0
GK_IDS = {0x13: "GK_SAVE_CATCH", 0x14: "GK_SAVE_CATCH_DIVE", 0x15: "GK_SAVE_PARRY",
          0x16: "GK_SAVE_PARRY_DIVE", 0x19: "GK_SAVE_BEATEN", 0x07: "KICK_KEEPER_FROM_HANDS",
          0x08: "HOLD_UP_BALL", 0x0D: "PICKING_UP_BALL", 0x0E: "PLACE_BALL",
          0x0F: "DROP_BALL", 0x10: "THROW_IN"}
GK_ATTRS = {0x16A, 0x16B, 0x16C, 0x16D, 0x16E, 0x16F, 0x172, 0x174, 0x17E, 0x17F, 0x180}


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
    sites = defaultdict(list)
    for sname, va, vsz, rsz, rp in img.secs:
        if sname not in (".xtext", ".text", ".xcode"):
            continue
        blob = img.mm[rp:rp + rsz]
        for k in range(len(blob) - 5):
            if blob[k] != 0xE8:
                continue
            rel = struct.unpack_from("<i", blob, k + 1)[0]
            if (va + k + 5 + rel) & 0xFFFFFFFF != EMIT:
                continue
            site = va + k
            f = img.func_of(site)
            if not f:
                continue
            # look back 40 bytes for "mov edx, imm"
            back = img.read(site - 40, 40)
            aid = None
            ins_list = list(md.disasm(back, site - 40))
            for ins in ins_list:
                if ins.mnemonic == "mov" and ins.op_str.startswith("edx, 0x"):
                    try:
                        aid = int(ins.op_str.split(", ")[1], 16)
                    except ValueError:
                        pass
            if aid is None:
                continue
            sites[f[0]].append((site, aid))
    rows = []
    for fs, lst in sites.items():
        ids = {a for _, a in lst}
        if not (ids & set(GK_IDS)):
            continue
        code = img.read(fs, img.func_of(fs)[1] - fs)
        attrs = set()
        for ins in md.disasm(code, fs):
            for op in ins.operands:
                if op.type == capstone.x86.X86_OP_MEM:
                    d = op.mem.disp & 0xFFFFFFFF
                    if d in GK_ATTRS:
                        attrs.add(d)
        rows.append(dict(func=hex(fs), size=hex(img.func_of(fs)[1] - fs),
                         gk_action_ids={hex(a): GK_IDS[a] for a in sorted(ids & set(GK_IDS))},
                         n_gk_attr=len(attrs), gk_attrs=sorted(hex(a) for a in attrs),
                         sites=[hex(s) for s, _ in lst][:12]))
    rows.sort(key=lambda r: (-r["n_gk_attr"], -len(r["sites"])))
    p = Path("<fm27game>/tracks/t32_goalkeeper_ai_engine/work/gk_action_emitters.json")
    p.write_text(json.dumps(rows, indent=1), encoding="utf-8")
    print(f"{len(rows)} functions emit GK action ids")
    for r in rows:
        print(f"{r['func']} sz={r['size']:>7s} attrs={r['n_gk_attr']:2d} "
              f"{list(r['gk_action_ids'].values())} {[hex(int(x,16)) for x in []]}")


if __name__ == "__main__":
    main()
