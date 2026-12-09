#!/usr/bin/env python3
"""Full linear disassembly of the match-engine code window, collecting every
memory operand with a displacement inside the player attribute block
(0x15F..0x194) or the position-rating block (0x150..0x15E).

Unlike scan_attr_reads.py this uses capstone detail mode over a decoded
instruction stream, so SIB forms ([reg+reg*4+disp32]) and VEX encodings are
captured too.  Hits are grouped by containing function so we can rank the
routines that actually consume GK attributes at match time.
"""
from __future__ import annotations
import bisect, json, mmap, struct, sys
from collections import defaultdict
from pathlib import Path
import capstone

DLL = Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll")
ATTR_BASE = 0x15F
ATTR_NAMES = [
    "gk", "sr_def", "sr_att", "sr_tech", "sr_aer", "sr_ment", "sr_phys",
    "sr_gk_a", "sr_gk_b", "sr_gk_c", "sr_gk_d",
    "handling", "aerial_reach", "command_of_area", "communication",
    "kicking", "throwing", "anticipation", "decisions", "one_on_ones",
    "positioning", "reflexes", "first_touch", "technique", "passing",
    "dribbling", "tackling", "flair", "heading", "long_shots",
    "aggression", "composure", "work_rate", "long_throws", "eccentricity",
    "rushing_out", "punching", "acceleration", "free_kicks", "strength",
    "stamina", "pace", "jumping", "agility", "balance",
    "left_foot", "right_foot", "weaker_foot",
]
GK_CORE = {0x16A, 0x16B, 0x16C, 0x16D, 0x16E, 0x16F, 0x172, 0x174, 0x17E, 0x17F, 0x180}
LO, HI = 0x02600000, 0x02A00000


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

    def func_of(self, rva):
        i = bisect.bisect_right(self.begs, rva) - 1
        if i >= 0 and self.begs[i] <= rva < self.ends[i]:
            return self.begs[i], self.ends[i]
        return None


def main():
    lo = int(sys.argv[1], 16) if len(sys.argv) > 1 else LO
    hi = int(sys.argv[2], 16) if len(sys.argv) > 2 else HI
    img = Img()
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    md.skipdata = True
    o = img.r2o(lo)
    blob = img.mm[o:o + (hi - lo)]
    per_func = defaultdict(lambda: defaultdict(int))
    float_funcs = defaultdict(int)
    FLOATS = {"movss", "addss", "subss", "mulss", "divss", "cvtsi2ss",
              "comiss", "ucomiss", "maxss", "minss", "roundss"}
    for ins in md.disasm(blob, lo):
        f = img.func_of(ins.address)
        if not f:
            continue
        if ins.id == 0:  # skipdata pseudo-instruction
            continue
        if ins.mnemonic in FLOATS:
            float_funcs[f[0]] += 1
        for op in ins.operands:
            if op.type != capstone.x86.X86_OP_MEM:
                continue
            d = op.mem.disp & 0xFFFFFFFF
            if 0x150 <= d <= 0x194:
                per_func[f[0]][d] += 1
    rows = []
    for fs, d in per_func.items():
        gk = {ATTR_NAMES[x - ATTR_BASE] for x in d if x in GK_CORE}
        rows.append(dict(func=hex(fs), size=hex(img.func_of(fs)[1] - fs),
                         floats=float_funcs.get(fs, 0),
                         n_gk=len(gk), gk=sorted(gk),
                         n_off=len(d),
                         offs={hex(k): (ATTR_NAMES[k - ATTR_BASE] if 0 <= k - ATTR_BASE < len(ATTR_NAMES) else "?") for k in sorted(d)}))
    rows.sort(key=lambda r: (-r["n_gk"], -r["floats"], -r["n_off"]))
    out = Path(f"<fm27game>/tracks/t32_goalkeeper_ai_engine/work/match_region_attrs.json")
    out.write_text(json.dumps(rows, indent=1), encoding="utf-8")
    print(f"functions touching attr block in {hex(lo)}..{hex(hi)}: {len(rows)}")
    for r in rows[:35]:
        print(f"{r['func']} sz={r['size']:>7s} fl={r['floats']:3d} gk={r['n_gk']:2d} "
              f"off={r['n_off']:2d} {','.join(r['gk'])}")


if __name__ == "__main__":
    main()
