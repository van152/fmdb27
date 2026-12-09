#!/usr/bin/env python3
"""Build reverse map: vfunc RVA -> (class name, vtable rva, slot index) for game_plugin.dll."""
from __future__ import annotations
import bisect, json, mmap, re, struct, sys
from collections import defaultdict
from pathlib import Path

DLL = Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll")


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

    def off2rva(self, off):
        for s in self.secs:
            if s["rp"] <= off < s["rp"] + s["rsz"]:
                return s["va"] + (off - s["rp"])
        return None

    def func_of(self, rva):
        i = bisect.bisect_right(self.begs, rva) - 1
        if 0 <= i < len(self.begs) and self.begs[i] <= rva < self.ends[i]:
            return self.begs[i]
        return None

    def is_exec(self, rva):
        for s in self.secs:
            if s["chars"] & 0x20000000 and s["va"] <= rva < s["va"] + max(s["vsz"], s["rsz"]):
                return True
        return False

    def read(self, rva, n):
        off = self.rva2off(rva)
        return b"" if off is None else self.mm[off:off + n]


def main():
    img = Img()
    # 1. collect mangled names + their TypeDescriptor RVA
    pat = re.compile(rb"\.\?A[VU][A-Za-z0-9_@?$]+@@\x00")
    td_by_rva = {}
    name_by_rva = {}
    for s in img.secs:
        if s["chars"] & 0x20000000 or s["rsz"] == 0:
            continue
        buf = img.mm[s["rp"]:s["rp"] + s["rsz"]]
        for m in pat.finditer(buf):
            name_rva = s["va"] + m.start()
            td_rva = name_rva - 16
            td_by_rva[td_rva] = m.group(0)[:-1].decode("latin1")
            name_by_rva[name_rva] = td_by_rva[td_rva]

    # 2. find CompleteObjectLocators referencing td_rva, then vtables referencing col
    col_va_to_name = {}
    for s in img.secs:
        if s["chars"] & 0x20000000 or s["rsz"] == 0:
            continue
        start, end = s["rp"], s["rp"] + s["rsz"]
        i = start
        while True:
            i = img.mm.find(b"\x01\x00\x00\x00", i, end)
            if i < 0:
                break
            if i - start >= 12 and i + 20 <= end:
                td_ref = struct.unpack_from("<I", img.mm, i + 12)[0]
                if td_ref in td_by_rva:
                    col_off = i
                    col_rva = s["va"] + (col_off - start)
                    self_ref = struct.unpack_from("<I", img.mm, col_off + 20)[0]
                    if self_ref == col_rva:
                        col_va_to_name[img.image_base + col_rva] = td_by_rva[td_ref]
            i += 4

    # 3. scan data sections for qword pointers to col_va; vtable starts at +8
    vfunc_map = {}
    vtables = {}
    for s in img.secs:
        if s["chars"] & 0x20000000 or s["rsz"] == 0:
            continue
        buf = img.mm[s["rp"]:s["rp"] + s["rsz"]]
        n = len(buf)
        for off in range(0, n - 8, 8):
            q = struct.unpack_from("<Q", buf, off)[0]
            nm = col_va_to_name.get(q)
            if not nm:
                continue
            vt_rva = s["va"] + off + 8
            idx = off + 8
            slots = []
            while idx + 8 <= n:
                fq = struct.unpack_from("<Q", buf, idx)[0]
                fr = fq - img.image_base
                if not img.is_exec(fr):
                    break
                slots.append(fr)
                idx += 8
            if slots:
                vtables[vt_rva] = dict(name=nm, slots=slots)
                for k, fr in enumerate(slots):
                    vfunc_map.setdefault(fr, []).append((vt_rva, nm, k))

    out = Path(r"<fm27game>/tracks/t32_goalkeeper_ai_engine/work/vfunc_index.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(
        dict(image_base=hex(img.image_base),
             n_classes=len(vtables),
             n_vfunc_keys=len(vfunc_map),
             vtables={hex(k): dict(name=v["name"], n=len(v["slots"]),
                                   slots=[hex(x) for x in v["slots"]]) for k, v in vtables.items()},
             vfunc_rev={hex(k): [dict(vt=hex(a), cls=b, slot=c) for a, b, c in v] for k, v in vfunc_map.items()}),
        indent=1), encoding="utf-8")
    print(f"classes={len(vtables)} vfuncs={len(vfunc_map)} -> {out}")


if __name__ == "__main__":
    main()
