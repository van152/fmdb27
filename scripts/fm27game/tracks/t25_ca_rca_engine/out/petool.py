#!/usr/bin/env python3
"""Generic static PE reader/disassembler/xref tool (works on editor.exe and game_plugin.dll)."""
from __future__ import annotations

import argparse
import bisect
import json
import mmap
import struct
import sys
from pathlib import Path

import numpy as np

DEFAULT = r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll"


class PE:
    def __init__(self, path=DEFAULT):
        self.path = path
        self.f = open(path, "rb")
        self.mm = mmap.mmap(self.f.fileno(), 0, access=mmap.ACCESS_READ)
        e = struct.unpack_from("<I", self.mm, 0x3C)[0]
        nsec = struct.unpack_from("<H", self.mm, e + 6)[0]
        optsz = struct.unpack_from("<H", self.mm, e + 20)[0]
        opt = e + 24
        self.ib = struct.unpack_from("<Q", self.mm, opt + 24)[0]
        self.exc_rva, self.exc_sz = struct.unpack_from("<II", self.mm, opt + 112 + 3 * 8)
        sh = opt + optsz
        self.secs = {}
        self.order = []
        for i in range(nsec):
            o = sh + i * 40
            name = self.mm[o:o + 8].rstrip(b"\0").decode("latin1")
            vsz, va, rsz, rp = struct.unpack_from("<IIII", self.mm, o + 8)
            ch = struct.unpack_from("<I", self.mm, o + 36)[0]
            self.secs[name] = dict(va=va, rp=rp, rsz=rsz, vsz=vsz, ch=ch)
            self.order.append(name)
        self._pd = None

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

    def read(self, rva, size):
        o = self.rva2off(rva)
        return b"" if o is None else self.mm[o:o + size]

    def pdata(self):
        if self._pd is None:
            o = self.rva2off(self.exc_rva)
            n = self.exc_sz // 12
            a = np.frombuffer(self.mm, dtype="<u4", count=n * 3, offset=o).reshape(-1, 3)
            self._pd = (a[:, 0].copy(), a[:, 1].copy())
        return self._pd

    def find_func(self, rva):
        b, e = self.pdata()
        if len(b) == 0:
            return None
        i = bisect.bisect_right(b, rva) - 1
        if i >= 0 and b[i] <= rva < e[i]:
            return int(b[i]), int(e[i])
        return None

    def annotate(self, rva):
        raw = self.read(rva, 80)
        if not raw:
            return ""
        nul = raw.find(b"\x00")
        if nul >= 3 and all(32 <= x < 127 for x in raw[:nul]):
            return f'str="{raw[:nul].decode("ascii")}"'
        if len(raw) >= 8:
            f32 = struct.unpack_from("<f", raw, 0)[0]
            f64 = struct.unpack_from("<d", raw, 0)[0]
            u32 = struct.unpack_from("<I", raw, 0)[0]
            u64 = struct.unpack_from("<Q", raw, 0)[0]
            p = [f"u32=0x{u32:X}", f"u64=0x{u64:X}"]
            if 1e-6 < abs(f32) < 1e7:
                p.append(f"f32={f32:.6g}")
            if 1e-6 < abs(f64) < 1e9:
                p.append(f"f64={f64:.6g}")
            return " ".join(p)
        return ""

    def disasm(self, rva, max_insns=250, max_bytes=0x8000):
        import capstone
        import re as _re
        fn = self.find_func(rva)
        end = fn[1] if fn and fn[1] > rva else rva + max_insns * 12
        sz = min(end - rva, max_bytes)
        code = self.read(rva, sz)
        md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        md.detail = True
        lines = []
        if fn:
            lines.append(f"; FUNC 0x{fn[0]:08X}..0x{fn[1]:08X} size=0x{fn[1]-fn[0]:X}")
        for i, ins in enumerate(md.disasm(code, self.ib + rva)):
            if i >= max_insns:
                break
            irva = ins.address - self.ib
            note = ""
            if ins.mnemonic in ("call", "jmp") and ins.op_str.startswith("0x"):
                try:
                    note = f" ; -> 0x{int(ins.op_str,16)-self.ib:08X}"
                except ValueError:
                    pass
            elif "rip" in ins.op_str:
                m = _re.search(r"rip\s*([+-])\s*0x([0-9a-fA-F]+)", ins.op_str)
                if m:
                    s = 1 if m.group(1) == "+" else -1
                    t = (ins.address + ins.size + int(m.group(2), 16) * s) - self.ib
                    note = f" ; [0x{t:08X}] {self.annotate(t)}"
            lines.append(f"0x{irva:08X}: {ins.mnemonic:<10} {ins.op_str}{note}")
        return "\n".join(lines)

    def xref(self, target, sections=None, limit=300, modrm=True):
        hits = []
        secs = sections or [n for n, s in self.secs.items() if s["ch"] & 0x20000000 or n in (".text", ".text1", ".tls$")]
        for name in secs:
            s = self.secs[name]
            buf = self.mm[s["rp"]:s["rp"] + s["rsz"]]
            for align in range(4):
                cnt = (s["rsz"] - align) // 4
                if cnt <= 0:
                    continue
                vals = np.frombuffer(buf, dtype="<i4", offset=align, count=cnt)
                idxs = np.arange(align, align + cnt * 4, 4, dtype=np.int64)
                m = np.nonzero(vals.astype(np.int64) + s["va"] + idxs + 4 == target)[0]
                for k in m:
                    off = int(idxs[k])
                    if modrm and (off < 1 or (buf[off - 1] & 0xC7) != 0x05):
                        continue
                    site = s["va"] + off - 2
                    fn = self.find_func(site)
                    hits.append({"sec": name, "site": hex(site), "func": hex(fn[0]) if fn else None})
                    if len(hits) >= limit:
                        return hits
        seen, out = set(), []
        for h in hits:
            k = (h["sec"], h["site"])
            if k in seen:
                continue
            seen.add(k)
            out.append(h)
        return out

    def dump(self, rva, n, dt):
        esz = np.dtype(dt).itemsize
        return np.frombuffer(self.read(rva, n * esz), dtype=dt)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pe", default=DEFAULT)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("disasm"); p.add_argument("rva"); p.add_argument("--max", type=int, default=250)
    p = sub.add_parser("xref"); p.add_argument("rva"); p.add_argument("--limit", type=int, default=300)
    p = sub.add_parser("pdata"); p.add_argument("rva")
    p = sub.add_parser("annotate"); p.add_argument("rva")
    p = sub.add_parser("dump"); p.add_argument("rva"); p.add_argument("n"); p.add_argument("--type", default="f32")
    p = sub.add_parser("secs")
    a = ap.parse_args()
    pe = PE(a.pe)
    try:
        if a.cmd == "disasm":
            print(pe.disasm(int(a.rva, 0), a.max))
        elif a.cmd == "xref":
            print(json.dumps(pe.xref(int(a.rva, 0), limit=a.limit), indent=1))
        elif a.cmd == "pdata":
            fn = pe.find_func(int(a.rva, 0))
            print(json.dumps({"begin": hex(fn[0]), "end": hex(fn[1])} if fn else None))
        elif a.cmd == "annotate":
            print(pe.annotate(int(a.rva, 0)))
        elif a.cmd == "dump":
            dt = {"f32": "<f4", "f64": "<f8", "u8": "u1", "i8": "i1", "u16": "<u2",
                  "i16": "<i2", "u32": "<u4", "i32": "<i4", "u64": "<u8"}[a.type]
            print(json.dumps(pe.dump(int(a.rva, 0), int(a.n), dt).tolist()))
        elif a.cmd == "secs":
            for n in pe.order:
                s = pe.secs[n]
                print(f"{n:10s} va=0x{s['va']:08X} rp=0x{s['rp']:08X} rsz=0x{s['rsz']:08X} ch=0x{s['ch']:08X}")
    finally:
        pe.close()


if __name__ == "__main__":
    main()
