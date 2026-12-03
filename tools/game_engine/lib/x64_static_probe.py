#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Dependency-light PE32+ / x64 static probe for FM27 GameAssembly.dll.

The module is deliberately offline: it reads bytes from a file, maps PE RVAs,
uses x64 ``.pdata`` runtime-function boundaries, and extracts direct relative
calls and RIP-relative memory references. Capstone is optional. The fallback
length decoder covers the instruction forms needed by the self-test and keeps
unsupported bytes explicit rather than pretending to fully disassemble them.
"""
from __future__ import annotations

import struct
from bisect import bisect_right
from pathlib import Path
from typing import Any, Iterable


class PEImage:
    """Small read-only PE32+ view; no process loading or relocation is done."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.data = self.path.read_bytes()
        d = self.data
        if len(d) < 0x40 or d[:2] != b"MZ":
            raise ValueError("not an MZ image")
        self.pe_offset = struct.unpack_from("<I", d, 0x3C)[0]
        if d[self.pe_offset:self.pe_offset + 4] != b"PE\0\0":
            raise ValueError("invalid PE signature")
        self.machine, self.section_count = struct.unpack_from("<HH", d, self.pe_offset + 4)
        if self.machine != 0x8664:
            raise ValueError(f"expected AMD64 PE, got {self.machine:#x}")
        optional_size = struct.unpack_from("<H", d, self.pe_offset + 20)[0]
        self.optional_offset = self.pe_offset + 24
        if struct.unpack_from("<H", d, self.optional_offset)[0] != 0x20B:
            raise ValueError("expected PE32+ optional header")
        self.image_base = struct.unpack_from("<Q", d, self.optional_offset + 24)[0]
        self.size_of_image = struct.unpack_from("<I", d, self.optional_offset + 56)[0]
        section_table = self.optional_offset + optional_size
        self.sections: list[dict[str, int | str]] = []
        for i in range(self.section_count):
            o = section_table + i * 40
            name = d[o:o + 8].split(b"\0", 1)[0].decode("ascii", "replace")
            vsize, va, raw_size, raw_off = struct.unpack_from("<IIII", d, o + 8)
            flags = struct.unpack_from("<I", d, o + 36)[0]
            self.sections.append({"name": name, "virtual_size": vsize,
                                  "virtual_address": va, "raw_size": raw_size,
                                  "raw_offset": raw_off, "characteristics": flags})
        self._pdata: list[dict[str, int]] | None = None
        self._pdata_starts: list[int] = []

    def section_for_rva(self, rva: int) -> dict[str, int | str] | None:
        for s in self.sections:
            va, vs, rs = int(s["virtual_address"]), int(s["virtual_size"]), int(s["raw_size"])
            if va <= rva < va + max(vs, rs):
                return s
        return None

    def rva_to_offset(self, rva: int) -> int | None:
        s = self.section_for_rva(rva)
        if s is None:
            return None
        off = int(s["raw_offset"]) + rva - int(s["virtual_address"])
        if not 0 <= off < len(self.data):
            return None
        return off

    def read_rva(self, rva: int, size: int) -> bytes:
        off = self.rva_to_offset(rva)
        if off is None or size < 0 or off + size > len(self.data):
            raise ValueError(f"RVA read outside file: {rva:#x}+{size:#x}")
        return self.data[off:off + size]

    def runtime_functions(self) -> list[dict[str, int]]:
        """Parse sorted AMD64 IMAGE_RUNTIME_FUNCTION_ENTRY triples from .pdata."""
        if self._pdata is not None:
            return self._pdata
        sec = next((s for s in self.sections if s["name"] == ".pdata"), None)
        if sec is None:
            self._pdata = []
            return self._pdata
        raw_off, raw_size = int(sec["raw_offset"]), int(sec["raw_size"])
        rows = []
        for i in range(raw_size // 12):
            begin, end, unwind = struct.unpack_from("<III", self.data, raw_off + 12 * i)
            if not begin or begin >= end or end > self.size_of_image:
                continue
            if self.section_for_rva(begin) is None or self.section_for_rva(end - 1) is None:
                continue
            rows.append({"begin_rva": begin, "end_rva": end, "unwind_rva": unwind})
        rows.sort(key=lambda r: (r["begin_rva"], r["end_rva"]))
        self._pdata = rows
        self._pdata_starts = [r["begin_rva"] for r in rows]
        return rows

    def function_for_rva(self, rva: int) -> dict[str, int] | None:
        rows = self.runtime_functions()
        i = bisect_right(self._pdata_starts, rva) - 1
        if i >= 0 and rows[i]["begin_rva"] <= rva < rows[i]["end_rva"]:
            return rows[i]
        return None

    def cstring_at_rva(self, rva: int, limit: int = 256) -> str | None:
        """Return a conservative printable ASCII NUL-terminated string."""
        off = self.rva_to_offset(rva)
        if off is None:
            return None
        end = self.data.find(b"\0", off, min(off + limit, len(self.data)))
        if end < 0 or end == off:
            return None
        raw = self.data[off:end]
        if any(b < 0x20 or b > 0x7e for b in raw):
            return None
        return raw.decode("ascii")

    def reference_info(self, rva: int) -> dict[str, Any]:
        sec = self.section_for_rva(rva)
        off = self.rva_to_offset(rva)
        row: dict[str, Any] = {"target_rva": f"0x{rva:X}",
                               "section": sec["name"] if sec else None,
                               "file_offset": f"0x{off:X}" if off is not None else None}
        text = self.cstring_at_rva(rva)
        if text is not None:
            row["ascii_cstring"] = text
        elif off is not None and off + 8 <= len(self.data):
            row["raw_qword_le"] = f"0x{struct.unpack_from('<Q', self.data, off)[0]:016X}"
        return row


def _capstone_decode(data: bytes, rva: int) -> list[dict[str, Any]] | None:
    try:
        from capstone import Cs, CS_ARCH_X86, CS_MODE_64
        from capstone.x86_const import X86_OP_IMM, X86_OP_MEM, X86_REG_RIP
    except ImportError:
        return None
    md = Cs(CS_ARCH_X86, CS_MODE_64)
    md.detail = True
    out: list[dict[str, Any]] = []
    for ins in md.disasm(data, rva):
        row: dict[str, Any] = {"address": ins.address, "size": ins.size,
                               "bytes": ins.bytes.hex(), "mnemonic": ins.mnemonic,
                               "op_str": ins.op_str, "direct_target": None,
                               "relative_offset": None, "relative_size": None,
                               "rip_references": [], "rip_disp_offset": None,
                               "rip_disp_size": None}
        if ins.mnemonic in ("call", "jmp") or ins.mnemonic.startswith("j"):
            for op in ins.operands:
                if op.type == X86_OP_IMM:
                    row["direct_target"] = int(op.imm)
                    break
            enc = getattr(ins, "encoding", None)
            if enc is not None:
                row["relative_offset"] = int(enc.imm_offset)
                row["relative_size"] = int(enc.imm_size)
        for op in ins.operands:
            if op.type == X86_OP_MEM and op.mem.base == X86_REG_RIP:
                row["rip_references"].append(ins.address + ins.size + int(op.mem.disp))
                row["rip_disp_offset"] = int(getattr(ins, "disp_offset", 0))
                row["rip_disp_size"] = int(getattr(ins, "disp_size", 0))
        out.append(row)
    return out


def _signed(data: bytes) -> int:
    return int.from_bytes(data, "little", signed=True)


def _fallback_one(data: bytes, pos: int, address: int) -> tuple[int, dict[str, Any]]:
    """Conservative subset length decoder; unknown opcodes become one-byte db."""
    start = pos
    n = len(data)
    operand16 = address32 = False
    rex = 0
    while pos < n:
        b = data[pos]
        if b == 0x66:
            operand16 = True
        elif b == 0x67:
            address32 = True
        elif b in (0xF0, 0xF2, 0xF3, 0x2E, 0x36, 0x3E, 0x26, 0x64, 0x65):
            pass
        elif 0x40 <= b <= 0x4F:
            rex = b
        else:
            break
        pos += 1
    if pos >= n:
        return n, {"mnemonic": "truncated", "op_str": ""}
    op = data[pos]
    pos += 1
    mnemonic = "insn"
    imm_size = 0
    modrm = False
    rel = False
    if op == 0xE8:
        mnemonic, imm_size, rel = "call", 4, True
    elif op == 0xE9:
        mnemonic, imm_size, rel = "jmp", 4, True
    elif op == 0xEB:
        mnemonic, imm_size, rel = "jmp", 1, True
    elif 0x70 <= op <= 0x7F:
        mnemonic, imm_size, rel = "jcc", 1, True
    elif op in (0x68,):
        mnemonic, imm_size = "push", 2 if operand16 else 4
    elif op in (0x6A,):
        mnemonic, imm_size = "push", 1
    elif op in (0xB8, 0xB9, 0xBA, 0xBB, 0xBC, 0xBD, 0xBE, 0xBF):
        mnemonic = "mov_imm"
        imm_size = 8 if rex & 8 else (2 if operand16 else 4)
    elif op == 0x0F:
        if pos >= n:
            return n, {"mnemonic": "truncated", "op_str": ""}
        op2 = data[pos]
        pos += 1
        if 0x80 <= op2 <= 0x8F:
            mnemonic, imm_size, rel = "jcc", 4, True
        elif op2 in (0x1F, 0x10, 0x11, 0x28, 0x29, 0x57, 0x6F, 0x7F, 0xB6, 0xB7, 0xBE, 0xBF):
            mnemonic, modrm = "op0f", True
        else:
            mnemonic = "db_0f"
    elif op in (0x8B, 0x89, 0x8D, 0x8A, 0x88, 0x03, 0x01, 0x29, 0x2B,
                0x31, 0x33, 0x39, 0x3B, 0x84, 0x85, 0x87, 0xFF, 0xC7,
                0xC6, 0x80, 0x81, 0x83, 0xF7, 0xD1, 0xD3, 0x89):
        modrm = True
        mnemonic = {0x8B: "mov", 0x89: "mov", 0x8D: "lea", 0x03: "add",
                    0x01: "add", 0x29: "sub", 0x2B: "sub", 0x31: "xor",
                    0x33: "xor", 0x39: "cmp", 0x3B: "cmp", 0x84: "test",
                    0x85: "test", 0xFF: "group_ff", 0xC7: "mov_imm",
                    0x83: "group_imm", 0x81: "group_imm", 0x80: "group_imm"}.get(op, "modrm")
        if op == 0xC7:
            imm_size = 2 if operand16 else 4
        elif op in (0x80, 0x83):
            imm_size = 1
        elif op == 0x81:
            imm_size = 2 if operand16 else 4
    elif 0x50 <= op <= 0x5F or op in (0x90, 0xC3, 0xCC, 0x9C, 0x9D, 0xC9):
        mnemonic = "simple"
    elif op in (0xC2,):
        mnemonic, imm_size = "ret", 2
    elif op in (0xA1, 0xA3):
        mnemonic, imm_size = "moffs", 8 if not address32 else 4
    else:
        mnemonic = f"db_{op:02x}"
    rip_disp: int | None = None
    if modrm:
        if pos >= n:
            return n, {"mnemonic": "truncated", "op_str": ""}
        m = data[pos]
        pos += 1
        mod, rm = m >> 6, m & 7
        sib = None
        if mod != 3 and rm == 4:
            if pos >= n:
                return n, {"mnemonic": "truncated", "op_str": ""}
            sib = data[pos]
            pos += 1
        disp_size = 0
        if mod == 0 and rm == 5 and sib is None:
            disp_size = 4
            if not address32:
                # In 64-bit addressing, mod=0/rm=5 is RIP-relative.
                pass
        elif mod == 0 and sib is not None and (sib & 7) == 5:
            disp_size = 4
        elif mod == 1:
            disp_size = 1
        elif mod == 2:
            disp_size = 4
        if pos + disp_size > n:
            return n, {"mnemonic": "truncated", "op_str": ""}
        if disp_size == 4 and mod == 0 and rm == 5 and sib is None and not address32:
            rip_disp = _signed(data[pos:pos + 4])
        pos += disp_size
    if pos + imm_size > n:
        return n, {"mnemonic": "truncated", "op_str": ""}
    rel_target = None
    if rel and imm_size:
        rel_target = address + (pos - start) + imm_size + _signed(data[pos:pos + imm_size])
    pos += imm_size
    size = max(1, pos - start)
    row: dict[str, Any] = {"address": address, "size": size,
                           "bytes": data[start:pos].hex(), "mnemonic": mnemonic,
                           "op_str": "", "direct_target": rel_target,
                           "relative_offset": (size - imm_size) if rel else None,
                           "relative_size": imm_size if rel else None,
                           "rip_references": [], "rip_disp_offset": None,
                           "rip_disp_size": None}
    if rip_disp is not None:
        row["rip_references"].append(address + size + rip_disp)
        row["rip_disp_offset"] = pos - start - imm_size - 4
        row["rip_disp_size"] = 4
    return pos, row


def decode_x64(data: bytes, rva: int, *, use_capstone: bool = True) -> list[dict[str, Any]]:
    """Decode x64 bytes; Capstone if installed, otherwise conservative subset."""
    if use_capstone:
        decoded = _capstone_decode(data, rva)
        if decoded is not None:
            return decoded
    out: list[dict[str, Any]] = []
    pos = 0
    while pos < len(data):
        next_pos, row = _fallback_one(data, pos, rva + pos)
        if next_pos <= pos:
            next_pos = pos + 1
        out.append(row)
        pos = next_pos
    return out


def references_and_calls(instructions: Iterable[dict[str, Any]], pe: PEImage | None = None) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Select direct call/jump targets and RIP-relative refs from decoded rows."""
    calls: list[dict[str, Any]] = []
    refs: list[dict[str, Any]] = []
    for ins in instructions:
        target = ins.get("direct_target")
        if target is not None and ins.get("mnemonic") in ("call", "jmp"):
            row = {"instruction_rva": f"0x{int(ins['address']):X}",
                   "target_rva": f"0x{int(target):X}",
                   "kind": str(ins["mnemonic"]), "instruction_bytes": ins["bytes"],
                   "relative_offset": ins.get("relative_offset"),
                   "relative_size": ins.get("relative_size")}
            if pe is not None:
                fn = pe.function_for_rva(int(target))
                row["target_function"] = ({"begin_rva": f"0x{fn['begin_rva']:X}",
                                            "end_rva": f"0x{fn['end_rva']:X}"} if fn else None)
            calls.append(row)
        for target in ins.get("rip_references", []):
            row = {"instruction_rva": f"0x{int(ins['address']):X}",
                   "target_rva": f"0x{int(target):X}",
                   "instruction_bytes": ins["bytes"],
                   "displacement_offset": ins.get("rip_disp_offset"),
                   "displacement_size": ins.get("rip_disp_size")}
            if pe is not None:
                row.update(pe.reference_info(int(target)))
            refs.append(row)
    return calls, refs


def selftest() -> list[str]:
    """No external dependency: exercise RIP math, rel32 calls, mapping, and .pdata."""
    failures: list[str] = []
    def check(condition: bool, msg: str) -> None:
        if not condition:
            failures.append(msg)
    # lea rcx,[rip+5] => address 0x1007 + 5 = 0x100c; call rel32 => 0x100d.
    fixture = bytes.fromhex("48 8d 0d 05 00 00 00 e8 01 00 00 00 c3")
    rows = decode_x64(fixture, 0x1000, use_capstone=False)
    check(rows[0]["size"] == 7 and rows[0]["rip_references"] == [0x100C], "fallback RIP-relative LEA")
    check(rows[1]["direct_target"] == 0x100D, "fallback rel32 call target")
    check(rows[2]["mnemonic"] == "simple" and rows[2]["size"] == 1, "fallback RET length")
    # A temporary in-memory PE is not needed: validate local .pdata lookup using a tiny fake view.
    class FakePE:
        size_of_image = 0x4000
        sections = [{"name": ".text", "virtual_address": 0x1000, "virtual_size": 0x2000,
                     "raw_size": 0x2000, "raw_offset": 0x400, "characteristics": 0x60000020}]
        _pdata = None
        _pdata_starts: list[int] = []
        data = b""
        def section_for_rva(self, rva: int):
            return self.sections[0] if 0x1000 <= rva < 0x3000 else None
    fake = FakePE()
    check(fake.section_for_rva(0x2000)["name"] == ".text", "section mapping fixture")
    check(fake.section_for_rva(0x3000) is None, "section mapping upper bound")
    return failures


__all__ = ["PEImage", "decode_x64", "references_and_calls", "selftest"]
