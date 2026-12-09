#!/usr/bin/env python3
"""T25 CA/RCA static scanner for FM27 game_plugin.dll.

Extends t25_re_toolkit with:
  * code-region aware scans (both .xtext AND .tls$ which is the real 2nd code section)
  * RIP-relative xref scan over every section
  * ModRM disp32 scan (mod=10) for struct-offset accesses
"""
from __future__ import annotations

import bisect
import json
import mmap
import struct
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, r"<fm27game>/scripts")
from t25_re_toolkit import PluginToolkit, DLL  # noqa: E402

CODE_SECS = (".xtext", ".tls$")


class Scanner(PluginToolkit):
    def __init__(self):
        super().__init__()
        self._load_pdata()
        self._beg = self._pdata_beg
        self._end = self._pdata_end
        self.code = []
        for s in self.secs:
            if s["name"] in CODE_SECS and s["rsz"]:
                self.code.append(s)

    # ---------- function lookup ----------
    def func_of(self, rva: int):
        i = bisect.bisect_right(self._beg, rva) - 1
        if i >= 0 and self._beg[i] <= rva < self._end[i]:
            return self._beg[i], self._end[i]
        return None

    # ---------- RIP-relative xref ----------
    def xref_rip(self, target_rva: int, limit: int = 400, secs=None):
        out = []
        for s in self.secs:
            if secs and s["name"] not in secs:
                continue
            if not s["rsz"]:
                continue
            buf = self.mm[s["rp"] : s["rp"] + s["rsz"]]
            n = len(buf)
            base = s["va"]
            for align in range(4):
                end = n - ((n - align) % 4)
                if end <= align:
                    continue
                cnt = (end - align) // 4
                vals = np.frombuffer(buf, dtype="<i4", offset=align, count=cnt).astype(np.int64)
                idxs = np.arange(align, end, 4, dtype=np.int64)
                m = np.nonzero(vals + base + idxs + 4 == target_rva)[0]
                for k in m:
                    off = int(idxs[k])
                    if off < 1:
                        continue
                    modrm = buf[off - 1]
                    if (modrm & 0xC7) != 0x05:
                        continue
                    site = base + off - 1
                    fn = self.func_of(site)
                    out.append(
                        {
                            "site": hex(site),
                            "sec": s["name"],
                            "modrm": hex(modrm),
                            "func": hex(fn[0]) if fn else None,
                            "func_end": hex(fn[1]) if fn else None,
                        }
                    )
                    if len(out) >= limit:
                        return out
        return out

    # ---------- absolute (non-RIP) pointer xref in data sections ----------
    def xref_ptr(self, target_rva: int, limit: int = 200):
        """Find 8-byte absolute VA (image_base+target) and 4-byte RVA occurrences."""
        out = []
        pats = [(struct.pack("<Q", self.image_base + target_rva), "va64"),
                (struct.pack("<I", target_rva), "rva32")]
        for s in self.secs:
            if not s["rsz"]:
                continue
            start, end = s["rp"], s["rp"] + s["rsz"]
            for pat, kind in pats:
                idx = start
                while True:
                    idx = self.mm.find(pat, idx, end)
                    if idx < 0:
                        break
                    out.append({"fileoff": hex(idx), "rva": hex(s["va"] + idx - start), "sec": s["name"], "kind": kind})
                    idx += 1
                    if len(out) >= limit:
                        return out
        return out

    # ---------- disp32 struct-offset scan ----------
    def scan_disp(self, lo: int, hi: int, limit: int = 2000000):
        """Find `modrm(mod=10) disp32` where lo <= disp32 <= hi, in code sections."""
        out = []
        for s in self.code:
            buf = self.mm[s["rp"] : s["rp"] + s["rsz"]]
            n = len(buf)
            base = s["va"]
            for align in range(4):
                end = n - ((n - align) % 4)
                if end <= align:
                    continue
                cnt = (end - align) // 4
                vals = np.frombuffer(buf, dtype="<i4", offset=align, count=cnt)
                idxs = np.arange(align, end, 4, dtype=np.int64)
                m = np.nonzero((vals >= lo) & (vals <= hi))[0]
                for k in m:
                    off = int(idxs[k])
                    if off < 1:
                        continue
                    modrm = buf[off - 1]
                    if (modrm & 0xC0) != 0x80:
                        continue
                    rm = modrm & 7
                    # rm==4 means SIB follows the disp, still valid; rm==5 with mod=10 is disp32 non-RIP
                    site = base + off - 1
                    out.append((site, int(vals[k]), modrm, rm, s["name"]))
        return out

    # ---------- byte-pattern scan in code sections ----------
    def scan_bytes(self, pat: bytes, limit: int = 100000):
        out = []
        for s in self.code:
            start, end = s["rp"], s["rp"] + s["rsz"]
            idx = start
            while True:
                idx = self.mm.find(pat, idx, end)
                if idx < 0:
                    break
                out.append(s["va"] + idx - start)
                idx += 1
                if len(out) >= limit:
                    return out
        return out

    # ---------- capstone disasm with rich annotation ----------
    def dis(self, rva: int, n: int = 400, end_rva: int | None = None):
        import capstone, re
        if end_rva is None:
            fn = self.func_of(rva)
            end_rva = fn[1] if fn else rva + n * 15
        sz = max(16, min(end_rva - rva, 0x40000))
        code = self.read_rva(rva, sz)
        md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        md.detail = True
        lines = []
        if end_rva:
            lines.append(f"; FUNC 0x{rva:08X} .. 0x{end_rva:08X} (size=0x{end_rva-rva:X})")
        for i, ins in enumerate(md.disasm(code, self.image_base + rva)):
            if i >= n:
                break
            irva = ins.address - self.image_base
            note = ""
            if ins.mnemonic in ("call", "jmp") and ins.op_str.startswith("0x"):
                try:
                    note = f" ; -> 0x{int(ins.op_str,16)-self.image_base:08X}"
                except ValueError:
                    pass
            elif "rip" in ins.op_str:
                m = re.search(r"rip\s*([+-])\s*0x([0-9a-fA-F]+)", ins.op_str)
                if m:
                    sgn = 1 if m.group(1) == "+" else -1
                    trva = (ins.address + ins.size + sgn * int(m.group(2), 16)) - self.image_base
                    note = f" ; [0x{trva:08X}] {self.annotate_rip(trva)}"
            lines.append(f"0x{irva:08X}: {ins.mnemonic:<10} {ins.op_str}{note}")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# strict operand scan: require a real load/store opcode before the ModRM
# ---------------------------------------------------------------------------
# opcode sequences that may precede a ModRM with disp32
_OPC = {
    (0x0F, 0xB6): "movzx r32, r/m8",
    (0x0F, 0xB7): "movzx r32, r/m16",
    (0x0F, 0xBE): "movsx r32, r/m8",
    (0x0F, 0xBF): "movsx r32, r/m16",
    (0x8A,): "mov r8, r/m8",
    (0x8B,): "mov r32/64, r/m32/64",
    (0x0F, 0x10): "movups/movss load",
    (0x0F, 0x11): "movups/movss store",
    (0xF3, 0x0F, 0x10): "movss load",
    (0xF2, 0x0F, 0x10): "movsd load",
    (0xF3, 0x0F, 0x11): "movss store",
    (0xF2, 0x0F, 0x11): "movsd store",
    (0x0F, 0x28): "movaps load",
    (0x0F, 0x29): "movaps store",
    (0x66, 0x0F, 0x6F): "movdqa load",
    (0x66, 0x0F, 0x7F): "movdqa store",
    (0x0F, 0x6F): "movq/movdqu load",
    (0x0F, 0x7F): "movq/movdqu store",
    (0x3A, 0x0F): "???",
    (0x0F, 0xAF): "imul r, r/m",
    (0x0F, 0x59): "mulps",
    (0x0F, 0x58): "addps",
    (0x0F, 0x5C): "subps",
    (0x0F, 0x2E): "ucomiss",
    (0x0F, 0x2F): "comiss",
    (0x0F, 0xC6): "shufps",
    (0x0F, 0xD6): "movq store",
    (0x0F, 0x7E): "movq/movd load",
    (0x0F, 0x6E): "movd load",
    (0x0F, 0x60): "punpcklbw",
    (0x0F, 0x61): "punpcklwd",
    (0x0F, 0x62): "punpckldq",
    (0x0F, 0x6C): "punpcklqdq",
    (0x0F, 0x74): "pcmpeqb",
    (0x0F, 0xD4): "paddq",
    (0x0F, 0xFE): "paddd",
    (0x0F, 0xFA): "psubd",
    (0x0F, 0xDB): "pand",
    (0x0F, 0xEF): "pxor",
    (0x0F, 0x38): "ssse3",
}


def strict_disp_scan(sc: "Scanner", lo: int, hi: int):
    """Return list of (site_rva, disp, kind, func_begin, func_end)."""
    out = []
    for s in sc.code:
        buf = sc.mm[s["rp"] : s["rp"] + s["rsz"]]
        n = len(buf)
        base = s["va"]
        for align in range(4):
            end = n - ((n - align) % 4)
            if end <= align:
                continue
            cnt = (end - align) // 4
            vals = np.frombuffer(buf, dtype="<i4", offset=align, count=cnt)
            idxs = np.arange(align, end, 4, dtype=np.int64)
            m = np.nonzero((vals >= lo) & (vals <= hi))[0]
            for k in m:
                off = int(idxs[k])
                if off < 5:
                    continue
                modrm = buf[off - 1]
                if (modrm & 0xC0) != 0x80:
                    continue
                kind = None
                for plen in (1, 2, 3):
                    seq = tuple(buf[off - 1 - plen : off - 1])
                    if seq in _OPC:
                        kind = _OPC[seq]
                        break
                if kind is None:
                    continue
                site = base + off - 1
                fn = sc.func_of(site)
                if fn is None:
                    continue
                out.append((site, int(vals[k]), kind, fn[0], fn[1]))
    return out
