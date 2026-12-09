#!/usr/bin/env python3
"""Deep-dump candidate GK functions: attributes read, float constants, call targets."""
from __future__ import annotations
import bisect, json, mmap, re, struct, sys
from collections import defaultdict
from pathlib import Path
import capstone

DLL = Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll")

ATTR_ORDER = """crossing dribbling finishing heading long_shots marking off_the_ball passing penalty_taking
tackling vision handling aerial_reach command_of_area communication kicking throwing anticipation decisions
one_on_ones positioning reflexes first_touch technique left_foot right_foot flair corners teamwork work_rate
long_throws eccentricity rushing_out punching acceleration free_kicks strength stamina pace jumping_reach
leadership dirtiness balance bravery consistency aggression agility important_matches injury_proneness
versatility natural_fitness determination composure concentration""".split()
BASE = 0x15F
IDX2NAME = {BASE + i: n for i, n in enumerate(ATTR_ORDER)}
GK_ATTRS = {"handling", "aerial_reach", "command_of_area", "communication", "kicking", "throwing",
            "one_on_ones", "reflexes", "eccentricity", "rushing_out", "punching"}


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
        self.begs, self.ends = [], []
        for i in range(cnt):
            b, en, _ = struct.unpack_from("<III", self.mm, o + i * 12)
            self.begs.append(b)
            self.ends.append(en)

    def rva2off(self, rva):
        for s in self.secs:
            if s["va"] <= rva < s["va"] + s["rsz"]:
                return s["rp"] + (rva - s["va"])
        return None

    def read(self, rva, n):
        off = self.rva2off(rva)
        return b"" if off is None else self.mm[off:off + n]

    def func_of(self, rva):
        i = bisect.bisect_right(self.begs, rva) - 1
        if 0 <= i < len(self.begs) and self.begs[i] <= rva < self.ends[i]:
            return self.begs[i], self.ends[i]
        return None

    def str_at(self, rva, maxlen=96):
        raw = self.read(rva, maxlen)
        nul = raw.find(b"\x00")
        if nul >= 4:
            try:
                s = raw[:nul].decode("ascii")
            except UnicodeDecodeError:
                return None
            if s.isprintable():
                return s
        return None


def deep_dump(img, fn_rva, end_rva, max_insns=4000):
    code = img.read(fn_rva, end_rva - fn_rva)
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    attrs, floats, calls, consts, strs, bitops = [], [], [], [], [], []
    insns = []
    for ins in md.disasm(code, img.image_base + fn_rva):
        if len(insns) >= max_insns:
            break
        irva = ins.address - img.image_base
        insns.append(ins)
        # attribute reads via 0F B6 disp32
        if ins.mnemonic in ("movzx", "mov") and "byte ptr" in ins.op_str and len(ins.bytes) >= 7:
            b = ins.bytes
            if b[0] == 0x0F and b[1] == 0xB6 and (b[2] & 0xC0) == 0x80:
                disp = struct.unpack_from("<i", b, 3)[0]
                nm = IDX2NAME.get(disp)
                if nm:
                    attrs.append((irva, nm))
        if "rip" in ins.op_str:
            m = re.search(r"rip\s*\+\s*0x([0-9a-fA-F]+)", ins.op_str)
            if m:
                trva = ins.address + ins.size + int(m.group(1), 16) - img.image_base
                s = img.str_at(trva)
                if s:
                    strs.append((irva, s))
                raw = img.read(trva, 8)
                if len(raw) >= 4:
                    f32 = struct.unpack_from("<f", raw, 0)[0]
                    if 1e-4 < abs(f32) < 1e6 and abs(f32) not in (0.0,):
                        floats.append((irva, round(f32, 6)))
        if ins.mnemonic in ("call", "jmp") and ins.op_str.startswith("0x"):
            t = int(ins.op_str, 16) - img.image_base
            calls.append((irva, t))
        if ins.mnemonic in ("cmp", "test") and ("0x" in ins.op_str or ins.op_str.endswith("h")):
            consts.append((irva, ins.mnemonic, ins.op_str))
        if ins.mnemonic in ("bt", "and") and ", 0x" in ins.op_str:
            bitops.append((irva, ins.op_str))
    return dict(func=fn_rva, end=end_rva, n_insns=len(insns),
                attrs=attrs, floats=floats, calls=calls, strs=strs)


def scan_gk_functions(img):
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
                        hits.append((s["va"] + i, nm))
            i += 1
    byfn = defaultdict(list)
    for rva, nm in hits:
        f = img.func_of(rva)
        if f:
            byfn[f[0]].append(nm)
    out = []
    for fn, names in byfn.items():
        gk = sorted(set(names) & GK_ATTRS)
        out.append(dict(func=fn, n=len(names), gk=gk, n_gk=len(gk), attrs=sorted(set(names))))
    out.sort(key=lambda r: (-r["n_gk"], -r["n"]))
    return out


def main():
    img = Img()
    cand = scan_gk_functions(img)
    sel = [c for c in cand if c["n_gk"] >= 2][:60]
    report = []
    for c in sel:
        f = img.func_of(c["func"])
        if not f:
            continue
        d = deep_dump(img, f[0], f[1])
        d.update(gk=c["gk"], n_attr=len(d["attrs"]), n_flt=len(d["floats"]))
        report.append(d)
    out = Path(r"<fm27game>/tracks/t32_goalkeeper_ai_engine/work/gk_funcs_deep.json")
    out.write_text(json.dumps(report, indent=1), encoding="utf-8")
    for d in report:
        uniq_f = sorted({v for _, v in d["floats"]})
        print(f"0x{d['func']:08X} insns={d['n_insns']:5d} gk={','.join(d['gk'])}")
        print(f"    floats({len(uniq_f)}): {uniq_f[:18]}")
        ss = sorted({s for _, s in d['strs']})
        if ss:
            print(f"    strs: {ss[:8]}")


if __name__ == "__main__":
    main()
