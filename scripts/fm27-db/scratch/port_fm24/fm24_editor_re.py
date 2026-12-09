#!/usr/bin/env python3
"""Locate FM24 editor.exe internals needed to drive Import / Prepare / Test / Save headlessly.

Pure static analysis (capstone + pefile), read-only on the game binary.
"""
from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path

import pefile
from capstone import CS_ARCH_X86, CS_MODE_64, Cs

EXE = Path(r"<steam-lib>/steamapps/common/Football Manager 2024 Editor\editor.exe")


class Image:
    def __init__(self, path: Path):
        self.path = path
        self.pe = pefile.PE(str(path), fast_load=True)
        self.data = path.read_bytes()
        self.base = self.pe.OPTIONAL_HEADER.ImageBase
        self.md = Cs(CS_ARCH_X86, CS_MODE_64)
        self.md.detail = True

    def rva2off(self, rva: int):
        for s in self.pe.sections:
            size = max(s.Misc_VirtualSize, s.SizeOfRawData)
            if s.VirtualAddress <= rva < s.VirtualAddress + size:
                return s.PointerToRawData + (rva - s.VirtualAddress)
        return None

    def off2rva(self, off: int):
        for s in self.pe.sections:
            if s.PointerToRawData <= off < s.PointerToRawData + s.SizeOfRawData:
                return s.VirtualAddress + (off - s.PointerToRawData)
        return None

    def read(self, rva: int, n: int) -> bytes:
        o = self.rva2off(rva)
        return self.data[o:o + n] if o is not None else b""

    def cstr(self, rva: int, limit: int = 96) -> str | None:
        raw = self.read(rva, limit)
        if not raw:
            return None
        txt = raw.split(b"\0")[0]
        if len(txt) < 3 or not all(32 <= c < 127 for c in txt):
            return None
        return txt.decode("ascii")

    def find_bytes(self, needle: bytes, limit: int = 0):
        out, i = [], self.data.find(needle)
        while i != -1:
            out.append(i)
            if limit and len(out) >= limit:
                break
            i = self.data.find(needle, i + 1)
        return out

    def xrefs_lea(self, target_rva: int):
        out = []
        for modrm in (0x05, 0x0D, 0x15, 0x1D, 0x25, 0x2D, 0x35, 0x3D):
            pat = b"\x48\x8d" + bytes([modrm])
            i = self.data.find(pat)
            while i != -1:
                if i + 7 <= len(self.data):
                    disp = struct.unpack("<i", self.data[i + 3:i + 7])[0]
                    rva = self.off2rva(i)
                    if rva is not None and rva + 7 + disp == target_rva:
                        out.append(rva)
                i = self.data.find(pat, i + 1)
        return out

    def calls_to(self, target_rva: int):
        out, i = [], 0
        while True:
            i = self.data.find(b"\xe8", i)
            if i < 0:
                break
            if i + 5 <= len(self.data):
                disp = struct.unpack("<i", self.data[i + 1:i + 5])[0]
                rva = self.off2rva(i)
                if rva is not None and rva + 5 + disp == target_rva:
                    out.append(rva)
            i += 1
        return out

    def disasm(self, rva: int, n: int):
        return list(self.md.disasm(self.read(rva, n), self.base + rva))

    def aligned_context(self, call_rva: int, span: int = 96, want: int = 14):
        """Disassemble the window that ends exactly on `call_rva`+5."""
        best = None
        for start in range(call_rva - span, call_rva):
            ins = self.disasm(start, (call_rva - start) + 5)
            if not ins:
                continue
            end = ins[-1].address - self.base + ins[-1].size
            if end == call_rva + 5 and ins[-1].mnemonic == "call":
                best = ins
                break
        return best[-want:] if best else []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", default=str(EXE))
    ap.add_argument("--callers-of", type=lambda s: int(s, 0), default=0x1089B0)
    ap.add_argument("--context", action="store_true")
    args = ap.parse_args()

    img = Image(Path(args.exe))
    if args.context:
        for c in img.calls_to(args.callers_of):
            print(f"--- call site {c:#x}")
            for ins in img.aligned_context(c):
                print(f"   {ins.address - img.base:#x}: {ins.mnemonic:8} {ins.op_str}")
        return 0

    print(f"image base {img.base:#x}, sections {len(img.pe.sections)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
