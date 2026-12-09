#!/usr/bin/env python3
"""Find GENUINE attribute reads: taint-track person69 = [player + 0x148], then collect
byte reads at person69+0x15F..0x194 (the 54-attribute block). This separates real
attribute access from same-offset false positives on unrelated structs."""
from __future__ import annotations
import bisect, json, mmap, struct
from collections import defaultdict
from pathlib import Path

import capstone

DLL = Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll")
ATTR_BASE = 0x15F
ATTR_END = 0x194

ORDER = """crossing dribbling finishing heading long_shots marking off_the_ball passing
penalty_taking tackling vision handling aerial_reach command_of_area communication kicking
throwing anticipation decisions one_on_ones positioning reflexes first_touch technique
left_foot right_foot flair corners teamwork work_rate long_throws eccentricity rushing_out
punching acceleration free_kicks strength stamina pace jumping_reach leadership dirtiness
balance bravery consistency aggression agility important_matches injury_proneness
versatility natural_fitness determination composure concentration""".split()


class Img:
    def __init__(self, path=DLL):
        self.f = open(path, "rb")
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
            ch = struct.unpack_from("<I", self.mm, o + 36)[0]
            self.secs.append(dict(name=name, va=va, vsz=vsz, rsz=rsz, rp=rp, chars=ch))
        exc_rva, exc_sz = struct.unpack_from("<II", self.mm, opt + 112 + 3 * 8)
        o = self.rva2off(exc_rva)
        self.begs, self.ends = [], []
        for i in range(exc_sz // 12):
            b, en, _ = struct.unpack_from("<III", self.mm, o + i * 12)
            self.begs.append(b)
            self.ends.append(en)

    def rva2off(self, rva):
        for s in self.secs:
            if s["va"] <= rva < s["va"] + s["rsz"]:
                return s["rp"] + (rva - s["va"])
        return None

    def read(self, rva, n):
        o = self.rva2off(rva)
        return b"" if o is None else self.mm[o:o + n]

    def func_of(self, rva):
        i = bisect.bisect_right(self.begs, rva) - 1
        if 0 <= i < len(self.begs) and self.begs[i] <= rva < self.ends[i]:
            return self.begs[i], self.ends[i]
        return None


def main():
    img = Img()
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    code_sec = next(s for s in img.secs if s["name"] == ".text")
    blob = img.read(code_sec["va"], code_sec["rsz"])
    found = defaultdict(list)   # func -> [(rva, attr_name, kind)]
    nfunc = 0
    for fi, (fs, fe) in enumerate(zip(img.begs, img.ends)):
        if not (code_sec["va"] <= fs < code_sec["va"] + code_sec["rsz"]):
            continue
        nfunc += 1
        if nfunc % 4000 == 0:
            print(f"  ..{nfunc} funcs, hits={len(found)}", flush=True)
        data = img.read(fs, fe - fs)
        persons = set()     # reg names currently holding person69
        hits = []
        for ins in md.disasm(data, img.base + fs):
            rva = ins.address - img.base
            ops = ins.operands
            # detect person69 derivation: mov reg, [player + 0x148]
            if ins.mnemonic == "mov" and len(ops) == 2 and ops[0].type == capstone.x86.X86_OP_REG \
                    and ops[1].type == capstone.x86.X86_OP_MEM \
                    and ops[1].mem.disp == 0x148 and ops[1].mem.base != 0:
                persons.add(ins.reg_name(ops[0].reg))
                continue
            # propagate register copies
            if ins.mnemonic == "mov" and len(ops) == 2 and ops[0].type == capstone.x86.X86_OP_REG \
                    and ops[1].type == capstone.x86.X86_OP_REG:
                d, s = ins.reg_name(ops[0].reg), ins.reg_name(ops[1].reg)
                if s in persons:
                    persons.add(d)
                else:
                    persons.discard(d)
                continue
            if ins.mnemonic == "lea" and len(ops) == 2 and ops[0].type == capstone.x86.X86_OP_REG:
                d = ins.reg_name(ops[0].reg)
                if ops[1].type == capstone.x86.X86_OP_MEM and ops[1].mem.base != 0 \
                        and ins.reg_name(ops[1].mem.base) in persons and ops[1].mem.disp == 0:
                    persons.add(d)
                else:
                    persons.discard(d)
                continue
            # attribute byte read
            if len(ops) >= 1 and ops[-1].type == capstone.x86.X86_OP_MEM and ops[-1].mem.base != 0:
                m = ops[-1].mem
                if ins.reg_name(m.base) in persons and ATTR_BASE <= m.disp <= ATTR_END:
                    idx = m.disp - ATTR_BASE
                    if 0 <= idx < len(ORDER):
                        kind = ins.mnemonic
                        if m.size == 1 and kind in ("movzx", "movsx", "cmp", "mov", "test"):
                            kind = "read8"
                        hits.append((rva, ORDER[idx], kind, m.disp))
            # any write to the person reg invalidates
            if len(ops) >= 1 and ops[0].type == capstone.x86.X86_OP_REG and ins.mnemonic not in (
                    "cmp", "test", "movzx", "movsx", "push", "call"):
                d = ins.reg_name(ops[0].reg)
                if ins.mnemonic != "mov":
                    persons.discard(d)
        if hits:
            found[(fs, fe)] = hits
    out = []
    for (fs, fe), hits in found.items():
        names = sorted({h[1] for h in hits})
        gk = sorted({h[1] for h in names if h[1] in (
            "handling", "aerial_reach", "command_of_area", "communication", "kicking",
            "throwing", "one_on_ones", "reflexes", "eccentricity", "rushing_out", "punching")})
        out.append(dict(rva=hex(fs), end=hex(fe), size=fe - fs, n_reads=len(hits),
                        n_attrs=len(names), gk_attrs=gk,
                        reads=[dict(rva=hex(h[0]), attr=h[1], kind=h[2], disp=hex(h[3])) for h in hits[:200]]))
    out.sort(key=lambda d: (-len(d["gk_attrs"]), -d["n_attrs"]))
    Path("<fm27game>/tracks/t32_goalkeeper_ai_engine/work/verified_attr_reads.json").write_text(
        json.dumps(out, indent=1), encoding="utf-8")
    print("funcs with tainted attr reads:", len(out))
    for d in out[:40]:
        print(f"{d['rva']} size=0x{d['size']:X} attrs={d['n_attrs']} gk={len(d['gk_attrs'])} "
              f"reads={d['n_reads']} {','.join(d['gk_attrs'])}")


if __name__ == "__main__":
    main()
