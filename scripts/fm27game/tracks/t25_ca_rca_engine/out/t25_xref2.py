#!/usr/bin/env python3
"""Combined RIP-relative xref scanner for FM27 game_plugin.dll.

Scans BOTH .xtext and .text (and optionally all sections) for ModRM RIP-relative
displacements resolving to a target RVA.  Pure static, file-only.
"""
from __future__ import annotations

import bisect
import json
import mmap
import struct
import sys
from pathlib import Path

import numpy as np

DLL = Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll")

# Full PE section table is parsed at runtime (names are shuffled in this build:
# .tls$ is the 308 MB main code section, .xcode is the .pdata exception directory).
CODE_SECTIONS = [".xtext", ".text", ".tls$", ".text1"]
DATA_SECTIONS = [".xdata", ".sdata", ".sxdata", ".data2", ".shared", ".bss"]


class Tool:
    def __init__(self):
        self.f = open(DLL, "rb")
        self.mm = mmap.mmap(self.f.fileno(), 0, access=mmap.ACCESS_READ)
        e_lfanew = struct.unpack_from("<I", self.mm, 0x3C)[0]
        nsec = struct.unpack_from("<H", self.mm, e_lfanew + 6)[0]
        optsz = struct.unpack_from("<H", self.mm, e_lfanew + 20)[0]
        opt = e_lfanew + 24
        self.image_base = struct.unpack_from("<Q", self.mm, opt + 24)[0]
        self.exc_rva, self.exc_sz = struct.unpack_from("<II", self.mm, opt + 112 + 3 * 8)
        sh = opt + optsz
        self.secs = {}
        self.sec_order = []
        for i in range(nsec):
            o = sh + i * 40
            name = self.mm[o:o + 8].rstrip(b"\0").decode("latin1")
            vsz, va, rsz, rp = struct.unpack_from("<IIII", self.mm, o + 8)
            ch = struct.unpack_from("<I", self.mm, o + 36)[0]
            self.secs[name] = dict(va=va, rp=rp, rsz=rsz, vsz=vsz, chars=ch)
            self.sec_order.append(name)
        self.SECTIONS = {k: (v["va"], v["rp"], v["rsz"]) for k, v in self.secs.items()}
        self._pdata = None

    def close(self):
        self.mm.close()
        self.f.close()

    def rva2off(self, rva):
        for n, s in self.secs.items():
            if s["va"] <= rva < s["va"] + s["rsz"]:
                return s["rp"] + (rva - s["va"])
        return None

    def sec_of(self, rva):
        for n, s in self.secs.items():
            if s["va"] <= rva < s["va"] + s["rsz"]:
                return n
        return None

    def read_rva(self, rva, size):
        off = self.rva2off(rva)
        return b"" if off is None else self.mm[off:off + size]

    # ---- pdata -------------------------------------------------------------
    def _load_pdata(self):
        if self._pdata is not None:
            return
        off = self.rva2off(self.exc_rva)
        if off is None:
            self._pdata = (np.zeros(0, dtype=np.uint32), np.zeros(0, dtype=np.uint32))
            return
        n = self.exc_sz // 12
        arr = np.frombuffer(self.mm, dtype="<u4", count=n * 3, offset=off).reshape(-1, 3)
        self._pdata = (arr[:, 0].copy(), arr[:, 1].copy())

    def find_func(self, rva):
        self._load_pdata()
        begs, ends = self._pdata
        if len(begs) == 0:
            return None
        i = bisect.bisect_right(begs, rva) - 1
        if i >= 0 and begs[i] <= rva < ends[i]:
            return int(begs[i]), int(ends[i])
        return None

    # ---- xref --------------------------------------------------------------
    def xref_data(self, target_rva, sections=None, limit=200, need_modrm=True):
        """Find RIP-relative disp32 sites resolving to target_rva."""
        sections = sections or CODE_SECTIONS
        hits = []
        for name in sections:
            va, rp, rsz = self.SECTIONS[name]
            buf = self.mm[rp:rp + rsz]
            for align in range(4):
                cnt = (rsz - align) // 4
                if cnt <= 0:
                    continue
                vals = np.frombuffer(buf, dtype="<i4", offset=align, count=cnt)
                idxs = np.arange(align, align + cnt * 4, 4, dtype=np.int64)
                m = np.nonzero(vals.astype(np.int64) + va + idxs + 4 == target_rva)[0]
                for k in m:
                    off = int(idxs[k])
                    if need_modrm:
                        if off < 1 or (buf[off - 1] & 0xC7) != 0x05:
                            continue
                        site = va + off - 2
                    else:
                        site = va + off - 2
                    fn = self.find_func(site)
                    hits.append({"section": name, "site": hex(site),
                                 "disp_at": hex(va + off),
                                 "func": hex(fn[0]) if fn else None})
                    if len(hits) >= limit:
                        return hits
        seen, out = set(), []
        for h in hits:
            k = (h["section"], h["disp_at"])
            if k in seen:
                continue
            seen.add(k)
            out.append(h)
        return out

    # ---- disasm ------------------------------------------------------------
    def disasm(self, rva, max_insns=200, max_bytes=0x4000):
        import capstone
        import re as _re
        fn = self.find_func(rva)
        end = fn[1] if fn and fn[1] > rva else rva + max_insns * 12
        sz = min(end - rva, max_bytes)
        code = self.read_rva(rva, sz)
        md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        md.detail = True
        lines = []
        if fn:
            lines.append(f"; FUNC 0x{fn[0]:08X}..0x{fn[1]:08X} size=0x{fn[1]-fn[0]:X}")
        for i, ins in enumerate(md.disasm(code, self.image_base + rva)):
            if i >= max_insns:
                break
            irva = ins.address - self.image_base
            note = ""
            if ins.mnemonic in ("call", "jmp") and ins.op_str.startswith("0x"):
                try:
                    t = int(ins.op_str, 16) - self.image_base
                    note = f" ; -> 0x{t:08X}"
                except ValueError:
                    pass
            elif "rip" in ins.op_str:
                m = _re.search(r"rip\s*([+-])\s*0x([0-9a-fA-F]+)", ins.op_str)
                if m:
                    s = 1 if m.group(1) == "+" else -1
                    trva = (ins.address + ins.size + int(m.group(2), 16) * s) - self.image_base
                    note = f" ; [0x{trva:08X}] {self.annotate(trva)}"
            lines.append(f"0x{irva:08X}: {ins.mnemonic:<10} {ins.op_str}{note}")
        return "\n".join(lines)

    def annotate(self, rva):
        raw = self.read_rva(rva, 64)
        if not raw:
            return ""
        nul = raw.find(b"\x00")
        if nul >= 3 and all(32 <= b < 127 for b in raw[:nul]):
            return f'str="{raw[:nul].decode("ascii")}"'
        if len(raw) >= 8:
            f32 = struct.unpack_from("<f", raw, 0)[0]
            f64 = struct.unpack_from("<d", raw, 0)[0]
            u32 = struct.unpack_from("<I", raw, 0)[0]
            u64 = struct.unpack_from("<Q", raw, 0)[0]
            p = [f"u32=0x{u32:X}"]
            if 1e-6 < abs(f32) < 1e7:
                p.append(f"f32={f32:.6g}")
            if 1e-6 < abs(f64) < 1e9:
                p.append(f"f64={f64:.6g}")
            return " ".join(p)
        return ""


def main():
    import argparse
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("xref")
    p.add_argument("rva")
    p.add_argument("--limit", type=int, default=200)
    p.add_argument("--all", action="store_true", help="scan all sections")
    p.add_argument("--loose", action="store_true", help="no ModRM check")
    p = sub.add_parser("disasm")
    p.add_argument("rva")
    p.add_argument("--max", type=int, default=200)
    p = sub.add_parser("pdata")
    p.add_argument("rva")
    p = sub.add_parser("annotate")
    p.add_argument("rva")
    p = sub.add_parser("dump")
    p.add_argument("rva")
    p.add_argument("n")
    p.add_argument("--type", default="f32")
    a = ap.parse_args()
    t = Tool()
    try:
        if a.cmd == "xref":
            secs = list(t.secs) if a.all else CODE_SECTIONS
            print(json.dumps(t.xref_data(int(a.rva, 0), secs, a.limit,
                                        need_modrm=not a.loose), indent=1))
        elif a.cmd == "disasm":
            print(t.disasm(int(a.rva, 0), a.max))
        elif a.cmd == "pdata":
            fn = t.find_func(int(a.rva, 0))
            print(json.dumps({"begin": hex(fn[0]), "end": hex(fn[1]),
                              "size": hex(fn[1] - fn[0])} if fn else None))
        elif a.cmd == "annotate":
            print(t.annotate(int(a.rva, 0)))
        elif a.cmd == "dump":
            dt = {"f32": "<f4", "f64": "<f8", "u8": "u1", "i8": "i1",
                  "u16": "<u2", "i16": "<i2", "u32": "<u4", "i32": "<i4",
                  "u64": "<u8"}[a.type]
            n = int(a.n)
            esz = np.dtype(dt).itemsize
            arr = np.frombuffer(t.read_rva(int(a.rva, 0), n * esz), dtype=dt)
            print(json.dumps(arr.tolist()))
    finally:
        t.close()


if __name__ == "__main__":
    main()
