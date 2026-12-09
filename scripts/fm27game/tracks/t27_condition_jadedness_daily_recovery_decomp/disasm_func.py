#!/usr/bin/env python3
"""T27-16: full-function disassembly of game_plugin.dll with operand annotation.

Resolves:
  * RIP-relative memory operands -> target RVA + .rdata/.sdata constant annotation (f32/f64/u32/i32)
  * [reg + disp32] field accesses -> labels field offsets 0x258/0x25A/0x25C and others
  * immediates -> hex + signed decimal
  * call/jmp targets -> RVA
Read-only static analysis.
"""
from __future__ import annotations

import bisect
import json
import struct
import sys
from pathlib import Path

sys.path.insert(0, r"<fm27game>/scripts")

import capstone

DLL = Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll")
IMAGE_BASE = 0x180000000

FIELD_LABELS = {0x258: "match_sharpness(0x258)", 0x25A: "jadedness(0x25A)", 0x25C: "condition(0x25C)"}


def load_pe():
    import pefile

    pe = pefile.PE(str(DLL))
    secs = []
    for s in pe.sections:
        name = s.Name.rstrip(b"\0").decode("latin1")
        secs.append(
            {
                "name": name,
                "va": s.VirtualAddress,
                "vsz": s.Misc_VirtualSize,
                "rsz": s.SizeOfRawData,
                "rp": s.PointerToRawData,
                "chars": s.Characteristics,
            }
        )
    ed = pe.OPTIONAL_HEADER.DATA_DIRECTORY[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_EXCEPTION"]]
    pdata_rva, pdata_size = ed.VirtualAddress, ed.Size
    pe.close()
    return secs, pdata_rva, pdata_size


def load_pdata(secs, mm, pdata_rva, pdata_size):
    off = None
    for s in secs:
        if s["va"] <= pdata_rva < s["va"] + max(s["vsz"], s["rsz"]):
            off = s["rp"] + (pdata_rva - s["va"])
            break
    raw = mm[off : off + pdata_size]
    cnt = len(raw) // 12
    begs, ends = [], []
    for i in range(cnt):
        b, e, _ = struct.unpack_from("<III", raw, i * 12)
        begs.append(b)
        ends.append(e)
    return begs, ends


def find_func(begs, ends, rva):
    idx = bisect.bisect_right(begs, rva) - 1
    if idx >= 0 and begs[idx] <= rva < ends[idx]:
        return begs[idx], ends[idx]
    return None


class DisAsm:
    def __init__(self):
        self.secs, self.pdata_rva, self.pdata_size = load_pe()
        f = open(DLL, "rb")
        self.mm = self.mmap_mmap(f)
        self.begs, self.ends = load_pdata(self.secs, self.mm, self.pdata_rva, self.pdata_size)
        self.md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        self.md.detail = True

    @staticmethod
    def mmap_mmap(f):
        import mmap

        return mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)

    def close(self):
        self.mm.close()

    def read_rva(self, rva, size):
        for s in self.secs:
            if s["va"] <= rva < s["va"] + max(s["vsz"], s["rsz"]):
                off = s["rp"] + (rva - s["va"])
                return self.mm[off : off + size]
        return b""

    def func_range(self, rva):
        return find_func(self.begs, self.ends, rva)

    def annotate_operand(self, op, ins_addr, ins_size):
        """Return annotation string for a single operand."""
        va_next = ins_addr + ins_size
        if op.type == capstone.x86.X86_OP_IMM:
            imm = op.imm
            s = "0x%X" % (imm & 0xFFFFFFFF)
            # signed interpretation
            if imm >= 0x80000000:
                s += " (%d)" % (imm - 0x100000000)
            elif imm > 0:
                s += " (%d)" % imm
            special = {0x2710: "=10000", 0xFE0C: "=-500(i16)", 0xFFFFFE0C: "=-500(i32)"}
            if (imm & 0xFFFFFFFF) in special:
                s += " [" + special[imm & 0xFFFFFFFF] + "]"
            if imm == 0xFFFFFE0C or imm == 0xFE0C:
                s += " [JADED_FLOOR -500]"
            if imm == 0x2710:
                s += " [CAP 10000]"
            return "imm=" + s
        if op.type == capstone.x86.X86_OP_MEM:
            parts = []
            base = op.mem.base
            index = op.mem.index
            scale = op.mem.scale
            disp = op.mem.disp
            if base == capstone.x86.X86_REG_RIP:
                target = va_next + disp
                trva = target - IMAGE_BASE
                ann = self._const_ann(trva)
                return "mem=[rip%+#x -> 0x%08X] %s" % (disp, trva, ann)
            parts.append("mem=[")
            if base != capstone.x86.X86_REG_INVALID:
                parts.append("base=%s" % self.md.reg_name(base))
                if base in (capstone.x86.X86_REG_RCX, capstone.x86.X86_REG_RBX, capstone.x86.X86_REG_RSI, capstone.x86.X86_REG_RDI, capstone.x86.X86_REG_RDX, capstone.x86.X86_REG_RAX, capstone.x86.X86_REG_R8, capstone.x86.X86_REG_R9):
                    if disp in FIELD_LABELS:
                        parts.append(" + %s" % FIELD_LABELS[disp])
                    elif disp != 0:
                        parts.append(" + 0x%X" % disp)
            if index != capstone.x86.X86_REG_INVALID:
                parts.append(" index=%s*%d" % (self.md.reg_name(index), scale))
            if disp != 0 and base != capstone.x86.X86_REG_RIP:
                if disp not in FIELD_LABELS:
                    parts.append(" + 0x%X" % disp)
            parts.append("]")
            return "".join(parts)
        if op.type == capstone.x86.X86_OP_REG:
            return "reg=%s" % self.md.reg_name(op.reg)
        return ""

    def _const_ann(self, trva):
        # Check which data section (non-executable) holds trva
        for s in self.secs:
            if s["chars"] & 0x20000000:
                continue
            if s["rsz"] == 0:
                continue
            if s["va"] <= trva < s["va"] + s["rsz"]:
                off = s["rp"] + (trva - s["va"])
                raw = self.mm[off : off + 8]
                anns = []
                if len(raw) >= 4:
                    u32 = struct.unpack_from("<I", raw, 0)[0]
                    i32 = struct.unpack_from("<i", raw, 0)[0]
                    f32 = struct.unpack_from("<f", raw, 0)[0]
                    anns.append("u32=0x%08X" % u32)
                    if u32 in (0x2710, 0xFFFFFE0C, 0xFE0C):
                        anns.append("COMPARAND!")
                    if abs(f32) > 1e-6 and abs(f32) < 1e7:
                        anns.append("f32=%g" % f32)
                    anns.append("i32=%d" % i32)
                if len(raw) >= 8:
                    f64 = struct.unpack_from("<d", raw, 0)[0]
                    u64 = struct.unpack_from("<Q", raw, 0)[0]
                    if abs(f64) > 1e-9 and abs(f64) < 1e9:
                        anns.append("f64=%g" % f64)
                    anns.append("u64=0x%016X" % u64)
                return "; DATA @0x%08X (%s): %s" % (trva, s["name"], " | ".join(anns))
                break
        return "; @0x%08X" % trva

    def disasm_func(self, rva, max_insns=5000):
        fn = self.func_range(rva)
        if fn:
            start, end = fn
        else:
            start, end = rva, rva + max_insns * 12
        size = min(end - start, max_insns * 15, 0x40000)
        code = self.read_rva(start, size)
        lines = []
        if fn:
            lines.append("; FUNC 0x%08X .. 0x%08X (size=0x%X)" % (start, end, end - start))
        for ins in self.md.disasm(code, IMAGE_BASE + start):
            irva = ins.address - IMAGE_BASE
            if irva >= end:
                break
            ops = []
            for op in ins.operands:
                ops.append(self.annotate_operand(op, ins.address, ins.size))
            opstr = ins.op_str
            ann = " | ".join(ops)
            # mark field accesses and comparands
            flag = ""
            if any("match_sharpness" in o or "jadedness" in o or "condition" in o for o in ops):
                flag = "  <-- PLAYER FIELD"
            if any("JADED_FLOOR" in o or "CAP 10000" in o or "COMPARAND" in o for o in ops):
                flag += "  <-- COMPARAND"
            lines.append("0x%08X: %-10s %s%s%s" % (irva, ins.mnemonic, opstr, ("  | " + ann) if ann else "", flag))
        return "\n".join(lines), (start, end)


def main():
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("rva", help="function RVA, e.g. 0x38667c0")
    ap.add_argument("--max", type=int, default=5000)
    ap.add_argument("--out", help="output txt path")
    args = ap.parse_args()

    rva = int(args.rva, 0)
    da = DisAsm()
    try:
        text, fr = da.disasm_func(rva, args.max)
        if args.out:
            Path(args.out).write_text(text, encoding="utf-8")
            print("written", args.out)
        else:
            print(text)
    finally:
        da.close()


if __name__ == "__main__":
    main()
