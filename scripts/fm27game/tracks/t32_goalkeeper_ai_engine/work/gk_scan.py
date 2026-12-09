#!/usr/bin/env python3
"""T32-03 static scanner: locate GK attribute reads in game_plugin.dll and cluster by function."""
from __future__ import annotations
import bisect, json, mmap, struct, sys
from collections import defaultdict
from pathlib import Path

DLL = Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll")

ATTR_ORDER = """crossing dribbling finishing heading long_shots marking off_the_ball passing penalty_taking
tackling vision handling aerial_reach command_of_area communication kicking throwing anticipation decisions
one_on_ones positioning reflexes first_touch technique left_foot right_foot flair corners teamwork work_rate
long_throws eccentricity rushing_out punching acceleration free_kicks strength stamina pace jumping_reach
leadership dirtiness balance bravery consistency aggression agility important_matches injury_proneness
versatility natural_fitness determination composure concentration""".split()
BASE = 0x15F
GK_ATTRS = {"handling", "aerial_reach", "command_of_area", "communication", "kicking", "throwing",
            "one_on_ones", "reflexes", "eccentricity", "rushing_out", "punching"}
IDX2NAME = {BASE + i: n for i, n in enumerate(ATTR_ORDER)}


class Img:
    def __init__(self, path=DLL):
        self.f = open(path, "rb")
        self.mm = mmap.mmap(self.f.fileno(), 0, access=mmap.ACCESS_READ)
        e = struct.unpack_from("<I", self.mm, 0x3C)[0]
        nsec = struct.unpack_from("<H", self.mm, e + 6)[0]
        optsz = struct.unpack_from("<H", self.mm, e + 20)[0]
        opt = e + 24
        self.image_base = struct.unpack_from("<Q", self.mm, opt + 24)[0]
        self.size_of_image = struct.unpack_from("<I", self.mm, opt + 56)[0]
        exc_rva, exc_sz = struct.unpack_from("<II", self.mm, opt + 112 + 3 * 8)
        sh = opt + optsz
        self.secs = []
        for i in range(nsec):
            o = sh + i * 40
            name = self.mm[o:o + 8].rstrip(b"\0").decode("latin1")
            vsz, va, rsz, rp = struct.unpack_from("<IIII", self.mm, o + 8)
            ch = struct.unpack_from("<I", self.mm, o + 36)[0]
            self.secs.append(dict(name=name, va=va, vsz=vsz, rsz=rsz, rp=rp, chars=ch))
        o = self.rva2off(exc_rva)
        cnt = exc_sz // 12
        begs, ends = [], []
        for i in range(cnt):
            b, en, _ = struct.unpack_from("<III", self.mm, o + i * 12)
            begs.append(b)
            ends.append(en)
        self.begs, self.ends = begs, ends

    def rva2off(self, rva):
        for s in self.secs:
            if s["va"] <= rva < s["va"] + s["rsz"]:
                return s["rp"] + (rva - s["va"])
        return None

    def off2rva(self, off):
        for s in self.secs:
            if s["rp"] <= off < s["rp"] + s["rsz"]:
                return s["va"] + (off - s["rp"])
        return None

    def func_of(self, rva):
        i = bisect.bisect_right(self.begs, rva) - 1
        if 0 <= i < len(self.begs) and self.begs[i] <= rva < self.ends[i]:
            return self.begs[i], self.ends[i]
        return None

    def read(self, rva, n):
        off = self.rva2off(rva)
        if off is None:
            return b""
        return self.mm[off:off + n]


def scan_attr_imm(img: Img):
    """Scan executable sections for `0F B6 /r` with mod=10 (disp32) whose disp is a match-attribute index."""
    hits = []
    for s in img.secs:
        if not (s["chars"] & 0x20000000):
            continue
        buf = img.mm[s["rp"]:s["rp"] + s["rsz"]]
        i = 0
        while True:
            i = buf.find(b"\x0f\xb6", i)
            if i < 0:
                break
            if i + 7 <= len(buf):
                modrm = buf[i + 2]
                if (modrm & 0xC0) == 0x80 and (modrm & 7) not in (4, 5):
                    disp = struct.unpack_from("<i", buf, i + 3)[0]
                    nm = IDX2NAME.get(disp)
                    if nm:
                        hits.append(dict(rva=s["va"] + i, attr=nm, imm=disp))
            i += 1
    return hits


def main():
    img = Img()
    hits = scan_attr_imm(img)
    print(f"total attr-imm reads: {len(hits)}", file=sys.stderr)
    byfn = defaultdict(list)
    for h in hits:
        f = img.func_of(h["rva"])
        if f:
            byfn[f[0]].append(h)
    ranked = []
    for fn, hs in byfn.items():
        names = {h["attr"] for h in hs}
        gk = names & GK_ATTRS
        ranked.append(dict(func=fn, n=len(hs), gk=sorted(gk), n_gk=len(gk),
                           attrs=sorted(names)))
    ranked.sort(key=lambda r: (-r["n_gk"], -r["n"]))
    out = Path(r"<fm27game>/tracks/t32_goalkeeper_ai_engine/work/gk_attr_reads.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(dict(attr_base=BASE, attr_order=ATTR_ORDER,
                                   total_reads=len(hits),
                                   per_func=ranked[:400]), indent=1), encoding="utf-8")
    for r in ranked[:30]:
        print(f"0x{r['func']:08X} reads={r['n']:4d} gk={r['n_gk']:2d} {','.join(r['gk'])}")


if __name__ == "__main__":
    main()
