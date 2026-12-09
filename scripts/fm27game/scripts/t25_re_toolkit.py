#!/usr/bin/env python3
"""T25 Fast mmap Static + RTTI + Xref + Disassembly Toolkit for FM27 game_plugin.dll (406,938,072 B)."""
from __future__ import annotations

import argparse
import bisect
import json
import mmap
import re
import struct
import sys
from pathlib import Path

import capstone

DLL = Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll")
RTTI_CACHE = Path(r"<fm27game>/runtime/live_t25/rtti_all.txt")


class PluginToolkit:
    def __init__(self, path: Path = DLL):
        self.path = path
        self.f = open(path, "rb")
        self.mm = mmap.mmap(self.f.fileno(), 0, access=mmap.ACCESS_READ)
        e_lfanew = struct.unpack_from("<I", self.mm, 0x3C)[0]
        nsec = struct.unpack_from("<H", self.mm, e_lfanew + 6)[0]
        optsz = struct.unpack_from("<H", self.mm, e_lfanew + 20)[0]
        opt = e_lfanew + 24
        self.image_base = struct.unpack_from("<Q", self.mm, opt + 24)[0]
        self.size_of_image = struct.unpack_from("<I", self.mm, opt + 56)[0]
        # Exception directory (index 3)
        self.exc_rva, self.exc_sz = struct.unpack_from("<II", self.mm, opt + 112 + 3 * 8)
        sh = opt + optsz
        self.secs = []
        for i in range(nsec):
            o = sh + i * 40
            name = self.mm[o : o + 8].rstrip(b"\0").decode("latin1")
            vsz, va, rsz, rp = struct.unpack_from("<IIII", self.mm, o + 8)
            chars = struct.unpack_from("<I", self.mm, o + 36)[0]
            self.secs.append(dict(name=name, va=va, vsz=vsz, rp=rp, rsz=rsz, chars=chars))
        self.exec_ranges = [
            (s["va"], s["va"] + max(s["vsz"], s["rsz"]))
            for s in self.secs
            if s["chars"] & 0x20000000
        ]
        self._pdata_beg = None
        self._pdata_end = None

    def close(self):
        self.mm.close()
        self.f.close()

    def off2rva(self, off: int) -> int | None:
        for s in self.secs:
            if s["rp"] <= off < s["rp"] + s["rsz"]:
                return s["va"] + (off - s["rp"])
        return None

    def rva2off(self, rva: int) -> int | None:
        for s in self.secs:
            if s["va"] <= rva < s["va"] + s["rsz"]:
                return s["rp"] + (rva - s["va"])
        return None

    def read_rva(self, rva: int, size: int) -> bytes:
        off = self.rva2off(rva)
        if off is None:
            return b""
        return self.mm[off : off + size]

    def is_exec_rva(self, rva: int) -> bool:
        return any(a <= rva < b for a, b in self.exec_ranges)

    def _load_pdata(self):
        if self._pdata_beg is not None:
            return
        off = self.rva2off(self.exc_rva)
        cnt = self.exc_sz // 12
        begs, ends = [], []
        for i in range(cnt):
            b, e, _ = struct.unpack_from("<III", self.mm, off + i * 12)
            begs.append(b)
            ends.append(e)
        self._pdata_beg = begs
        self._pdata_end = ends

    def find_func(self, rva: int) -> tuple[int, int] | None:
        self._load_pdata()
        idx = bisect.bisect_right(self._pdata_beg, rva) - 1
        if idx >= 0 and self._pdata_beg[idx] <= rva < self._pdata_end[idx]:
            return self._pdata_beg[idx], self._pdata_end[idx]
        return None

    def get_all_rtti(self) -> list[str]:
        if RTTI_CACHE.exists():
            return RTTI_CACHE.read_text(encoding="utf-8").splitlines()
        names = set()
        pat = re.compile(rb"\.\?A[VU][A-Za-z0-9_@?$]+@@\x00")
        for s in self.secs:
            if (s["chars"] & 0x20000000) or s["rsz"] == 0:
                continue
            chunk = self.mm[s["rp"] : s["rp"] + s["rsz"]]
            for m in pat.finditer(chunk):
                names.add(m.group(0)[:-1].decode("latin1"))
        res = sorted(names)
        RTTI_CACHE.parent.mkdir(parents=True, exist_ok=True)
        RTTI_CACHE.write_text("\n".join(res), encoding="utf-8")
        return res

    def resolve_vtable(self, mangled: str, max_vfuncs: int = 32):
        raw = mangled.encode("latin1") + b"\x00"
        pos = self.mm.find(raw)
        if pos < 0:
            return None, []
        td_rva = self.off2rva(pos - 16)
        if td_rva is None:
            return None, []
        pat = struct.pack("<I", td_rva)
        data_secs = [s for s in self.secs if not (s["chars"] & 0x20000000) and s["rsz"] > 0]
        vtables = []
        for s in data_secs:
            start, end = s["rp"], s["rp"] + s["rsz"]
            idx = start
            while True:
                idx = self.mm.find(pat, idx, end)
                if idx < 0:
                    break
                if idx - start >= 12:
                    sig, offset, cdoff = struct.unpack_from("<III", self.mm, idx - 12)
                    col_off = idx - 12
                    col_rva = s["va"] + (col_off - start)
                    if sig == 1 and col_off + 24 <= end:
                        p_self = struct.unpack_from("<I", self.mm, col_off + 20)[0]
                        if p_self == col_rva:
                            col_va = self.image_base + col_rva
                            col_pat = struct.pack("<Q", col_va)
                            for s2 in data_secs:
                                st2, en2 = s2["rp"], s2["rp"] + s2["rsz"]
                                vidx = st2
                                while True:
                                    vidx = self.mm.find(col_pat, vidx, en2)
                                    if vidx < 0:
                                        break
                                    vt_rva = s2["va"] + (vidx - st2) + 8
                                    vfuncs = []
                                    for k in range(max_vfuncs):
                                        if vidx + 8 + (k + 1) * 8 > en2:
                                            break
                                        q = struct.unpack_from("<Q", self.mm, vidx + 8 + k * 8)[0]
                                        r = q - self.image_base
                                        if self.is_exec_rva(r):
                                            vfuncs.append(r)
                                        else:
                                            break
                                    vtables.append({"vt_rva": hex(vt_rva), "offset": offset, "vfuncs": [hex(x) for x in vfuncs]})
                                    vidx += 8
                idx += 4
        return hex(td_rva), vtables

    def vtable_to_rtti(self, vt_rva: int) -> str | None:
        off = self.rva2off(vt_rva - 8)
        if off is None:
            return None
        col_va = struct.unpack_from("<Q", self.mm, off)[0]
        col_rva = col_va - self.image_base
        col_off = self.rva2off(col_rva)
        if col_off is None:
            return None
        td_rva = struct.unpack_from("<I", self.mm, col_off + 12)[0]
        td_off = self.rva2off(td_rva)
        if td_off is None:
            return None
        end = self.mm.find(b"\x00", td_off + 16, td_off + 256)
        if end < 0:
            return None
        return self.mm[td_off + 16 : end].decode("latin1", errors="replace")

    def annotate_rip(self, target_rva: int) -> str:
        raw = self.read_rva(target_rva, 64)
        if not raw:
            return ""
        # Check printable ASCII string
        nul = raw.find(b"\x00")
        if nul >= 4 and all(32 <= b < 127 for b in raw[:nul]):
            return f'str="{raw[:nul].decode("ascii")}"'
        # Check f32/f64
        if len(raw) >= 8:
            f32 = struct.unpack_from("<f", raw, 0)[0]
            f64 = struct.unpack_from("<d", raw, 0)[0]
            u32 = struct.unpack_from("<I", raw, 0)[0]
            parts = [f"u32=0x{u32:X}"]
            if 1e-6 < abs(f32) < 1e7:
                parts.append(f"f32={f32:.6g}")
            if 1e-6 < abs(f64) < 1e9:
                parts.append(f"f64={f64:.6g}")
            return " ".join(parts)
        return ""

    def disasm(self, rva: int, max_insns: int = 160):
        fn = self.find_func(rva)
        end_rva = fn[1] if fn and fn[1] > rva else rva + max_insns * 12
        sz = min(end_rva - rva, max_insns * 15, 0x20000)
        code = self.read_rva(rva, sz)
        md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        md.detail = True
        lines = []
        if fn:
            lines.append(f"; FUNC 0x{fn[0]:08X} .. 0x{fn[1]:08X} (size=0x{fn[1]-fn[0]:X})")
        for i, ins in enumerate(md.disasm(code, self.image_base + rva)):
            if i >= max_insns:
                break
            irva = ins.address - self.image_base
            note = ""
            # Check call target
            if ins.mnemonic in ("call", "jmp") and ins.op_str.startswith("0x"):
                try:
                    t = int(ins.op_str, 16) - self.image_base
                    note = f" ; -> 0x{t:08X}"
                except ValueError:
                    pass
            elif "rip" in ins.op_str:
                m = re.search(r"rip\s*([+-])\s*0x([0-9a-fA-F]+)", ins.op_str)
                if m:
                    sign = 1 if m.group(1) == "+" else -1
                    disp = int(m.group(2), 16) * sign
                    trva = (ins.address + ins.size + disp) - self.image_base
                    ann = self.annotate_rip(trva)
                    note = f" ; [0x{trva:08X}] {ann}"
            lines.append(f"0x{irva:08X}: {ins.mnemonic:<10} {ins.op_str}{note}")
        return "\n".join(lines)

    def xref_call(self, target_rva: int, limit: int = 100):
        # Scan .xtext for E8 rel32
        sec = next(s for s in self.secs if s["name"] == ".xtext")
        buf = self.mm[sec["rp"] : sec["rp"] + sec["rsz"]]
        base_va = sec["va"]
        hits = []
        pos = 0
        while True:
            pos = buf.find(b"\xE8", pos)
            if pos < 0 or pos + 5 > len(buf):
                break
            rel = struct.unpack_from("<i", buf, pos + 1)[0]
            if base_va + pos + 5 + rel == target_rva:
                site = base_va + pos
                fn = self.find_func(site)
                hits.append({"site": hex(site), "func": hex(fn[0]) if fn else None})
                if len(hits) >= limit:
                    break
            pos += 1
        return hits

    def xref_data(self, target_rva: int, limit: int = 100):
        # Fast scan .xtext for RIP-relative 4-byte disp matching target_rva (common ModRM [rip+disp32])
        sec = next(s for s in self.secs if s["name"] == ".xtext")
        buf = self.mm[sec["rp"] : sec["rp"] + sec["rsz"]]
        base_va = sec["va"]
        # Vectorized via numpy if available for blazing speed!
        import numpy as np
        arr = np.frombuffer(buf, dtype=np.uint8)
        # Check common RIP-relative instruction patterns: 48 8D / 4C 8D (lea), 48 8B / 4C 8B (mov), F3 0F 10 (movss), F2 0F 10 (movsd)
        hits = []
        # Find all offsets where (buf[i..i+4] as int32) + base_va + i + 4 == target_rva
        # Use strided int32 view at alignments 0..3
        n = len(buf)
        for align in range(4):
            end = n - ((n - align) % 4)
            if end <= align:
                continue
            vals = np.frombuffer(buf, dtype="<i4", offset=align, count=(end - align) // 4)
            idxs = np.arange(align, end, 4, dtype=np.int64)
            matches = np.nonzero(vals.astype(np.int64) + base_va + idxs + 4 == target_rva)[0]
            for m in matches:
                off = int(idxs[m])
                # Verify byte before disp32 has ModRM with mod=00, rm=101 -> (b & 0xC7) == 0x05
                if off >= 2 and (buf[off - 1] & 0xC7) == 0x05:
                    site = base_va + off - 3
                    fn = self.find_func(site)
                    hits.append({"approx_site": hex(site), "disp_rva": hex(base_va + off), "func": hex(fn[0]) if fn else None})
                    if len(hits) >= limit:
                        return hits
        return hits


def main():
    ap = argparse.ArgumentParser(description="T25 Static/RTTI/Xref Toolkit for FM27 game_plugin.dll")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_rtti = sub.add_parser("rtti")
    p_rtti.add_argument("pattern")
    p_rtti.add_argument("--limit", type=int, default=80)

    p_vt = sub.add_parser("vtable")
    p_vt.add_argument("mangled")
    p_vt.add_argument("--max-vfuncs", type=int, default=32)

    p_v2r = sub.add_parser("vtable-name")
    p_v2r.add_argument("vt_rva")

    p_dis = sub.add_parser("disasm")
    p_dis.add_argument("rva")
    p_dis.add_argument("--max", type=int, default=160)

    p_xc = sub.add_parser("xref-call")
    p_xc.add_argument("rva")
    p_xc.add_argument("--limit", type=int, default=80)

    p_xd = sub.add_parser("xref-data")
    p_xd.add_argument("rva")
    p_xd.add_argument("--limit", type=int, default=80)

    p_pd = sub.add_parser("pdata")
    p_pd.add_argument("rva")

    p_rd = sub.add_parser("read-f32")
    p_rd.add_argument("rva")
    p_rd.add_argument("count", type=int)

    args = ap.parse_args()
    tk = PluginToolkit()
    try:
        if args.cmd == "rtti":
            rx = re.compile(args.pattern, re.IGNORECASE)
            hits = [n for n in tk.get_all_rtti() if rx.search(n)]
            print(f"Total matches: {len(hits)}")
            for h in hits[: args.limit]:
                print(" ", h)
        elif args.cmd == "vtable":
            td, vts = tk.resolve_vtable(args.mangled, args.max_vfuncs)
            print(json.dumps({"mangled": args.mangled, "td_rva": td, "vtables": vts}, indent=2))
        elif args.cmd == "vtable-name":
            print(tk.vtable_to_rtti(int(args.vt_rva, 0)))
        elif args.cmd == "disasm":
            print(tk.disasm(int(args.rva, 0), args.max))
        elif args.cmd == "xref-call":
            print(json.dumps(tk.xref_call(int(args.rva, 0), args.limit), indent=2))
        elif args.cmd == "xref-data":
            print(json.dumps(tk.xref_data(int(args.rva, 0), args.limit), indent=2))
        elif args.cmd == "pdata":
            fn = tk.find_func(int(args.rva, 0))
            print(json.dumps({"begin": hex(fn[0]), "end": hex(fn[1]), "size": hex(fn[1] - fn[0])} if fn else None))
        elif args.cmd == "read-f32":
            raw = tk.read_rva(int(args.rva, 0), args.count * 4)
            vals = list(struct.unpack(f"<{len(raw)//4}f", raw))
            print(json.dumps(vals))
    finally:
        tk.close()


if __name__ == "__main__":
    main()
