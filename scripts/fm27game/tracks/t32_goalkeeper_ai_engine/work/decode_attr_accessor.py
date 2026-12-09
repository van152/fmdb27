#!/usr/bin/env python3
"""Decode the attribute-accessor switch in 0x04258370 (table 0x051FA1C8, 0x3B cases)
to recover the authoritative attribute-id -> person-offset map."""
from __future__ import annotations
import json, mmap, struct
from pathlib import Path
import capstone

DLL = Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll")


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

    def r2o(self, rva):
        for name, va, vsz, rsz, rp in self.secs:
            if va <= rva < va + rsz:
                return rp + (rva - va)
        return None

    def read(self, rva, n):
        o = self.r2o(rva)
        return b"" if o is None else self.mm[o:o + n]


NAMES = {0x15F: "crossing", 0x160: "dribbling", 0x161: "finishing", 0x162: "heading",
         0x163: "long_shots", 0x164: "marking", 0x165: "off_the_ball", 0x166: "passing",
         0x167: "penalty_taking", 0x168: "tackling", 0x169: "vision", 0x16A: "handling",
         0x16B: "aerial_reach", 0x16C: "command_of_area", 0x16D: "communication",
         0x16E: "kicking", 0x16F: "throwing", 0x170: "anticipation", 0x171: "decisions",
         0x172: "one_on_ones", 0x173: "positioning", 0x174: "reflexes",
         0x175: "first_touch", 0x176: "technique", 0x177: "left_foot", 0x178: "right_foot",
         0x179: "flair", 0x17A: "corners", 0x17B: "teamwork", 0x17C: "work_rate",
         0x17D: "long_throws", 0x17E: "eccentricity", 0x17F: "rushing_out",
         0x180: "punching", 0x181: "acceleration", 0x182: "free_kicks", 0x183: "strength",
         0x184: "stamina", 0x185: "pace", 0x186: "jumping_reach", 0x187: "leadership",
         0x188: "dirtiness", 0x189: "balance", 0x18A: "bravery", 0x18B: "consistency",
         0x18C: "aggression", 0x18D: "agility", 0x18E: "important_matches",
         0x18F: "injury_proneness", 0x190: "versatility", 0x191: "natural_fitness",
         0x192: "determination", 0x193: "composure", 0x194: "concentration"}


def main():
    img = Img()
    table = 0x51FA1C8
    n = 0x3B
    entries = struct.unpack_from(f"<{n}i", img.read(table, n * 4))
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    rows = []
    for aid, rel in enumerate(entries):
        tgt = (table + rel) & 0xFFFFFFFF
        code = img.read(tgt, 0x40)
        off = None
        kind = None
        for ins in md.disasm(code, img.base + tgt):
            op = ins.op_str
            if ins.mnemonic in ("movzx", "movsx", "mov") and "ptr [rcx + 0x" in op:
                off = int(op.split("[rcx + 0x")[1].split("]")[0], 16)
                kind = ins.mnemonic + ("16" if "word ptr" in op else "8")
                break
            if ins.mnemonic in ("mov", "movsx") and "ptr [rdx + 0x" in op:
                off = int(op.split("[rdx + 0x")[1].split("]")[0], 16)
                kind = ins.mnemonic + ("16" if "word ptr" in op else "8")
                break
            if ins.mnemonic == "jmp":
                break
        rows.append(dict(attr_id=aid, target=hex(tgt), offset=(hex(off) if off else None),
                         offset_int=off, read_kind=kind,
                         attr=NAMES.get(off) if off else None))
    Path("<fm27game>/tracks/t32_goalkeeper_ai_engine/work/attr_accessor_map.json").write_text(
        json.dumps(dict(func="0x04258370", table=hex(table), cases=n, rows=rows), indent=1),
        encoding="utf-8")
    for r in rows:
        print(f"id=0x{r['attr_id']:02X} off={str(r['offset']):8s} {str(r['attr']):18s} {r['read_kind']}")


if __name__ == "__main__":
    main()
