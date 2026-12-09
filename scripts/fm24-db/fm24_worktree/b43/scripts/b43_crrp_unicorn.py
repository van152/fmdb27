#!/usr/bin/env python3
"""Isolated Unicorn replay of crrp's native range arithmetic in editor.exe.

This maps only the PE page containing 0x141cf6055 and a private scratch stack;
it executes the arithmetic slice (not the editor process and not the full
builder) for counters 0..19, then compares the emitted stack values with the
static formula. It is a code-byte consistency probe, not L4 runtime evidence.

Usage:
  py -V:3.12 -I scripts/b43_crrp_unicorn.py
  py -V:3.12 -I scripts/b43_crrp_unicorn.py --json reports/editor_schema/enum_crrp_unicorn.json

Exit codes: 0 = all 20 isolated cases match, 1 = mismatch, 2 = usage / fatal.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PE_PATH = ROOT / "input" / "editor.exe"
START = 0x141CF6055
END = 0x141CF606D  # exclusive; ends after both dword stores, before helper calls
STACK_BASE = 0x70000000
OUT_DEFAULT = ROOT / "reports" / "editor_schema" / "enum_crrp_unicorn.json"


def read_va(pe, va: int, size: int) -> bytes:
    rva = va - pe.OPTIONAL_HEADER.ImageBase
    for section in pe.sections:
        begin = section.VirtualAddress
        end = begin + max(section.Misc_VirtualSize, section.SizeOfRawData)
        if begin <= rva < end:
            offset = section.PointerToRawData + rva - begin
            available = section.SizeOfRawData - (rva - begin)
            if size > available:
                raise ValueError(f"VA span {va:#x}+{size:#x} exceeds raw section bytes")
            data = pe.__data__[offset:offset + size]
            if len(data) != size:
                raise ValueError(f"short PE read at {va:#x}")
            return data
    raise ValueError(f"VA {va:#x} is not backed by a PE section")


def execute_cases(pe_path: Path) -> dict:
    import capstone
    import pefile
    from unicorn import UC_ARCH_X86, UC_MODE_64, UC_PROT_ALL, Uc
    from unicorn.x86_const import UC_X86_REG_RSP

    pe = pefile.PE(str(pe_path), fast_load=True)
    code_page = START & ~0xFFF
    code_bytes = read_va(pe, code_page, 0x1000)
    snippet = read_va(pe, START, END - START)
    code_hash = hashlib.sha256(snippet).hexdigest()
    image_hash = hashlib.sha256(pe_path.read_bytes()).hexdigest()

    uc = Uc(UC_ARCH_X86, UC_MODE_64)
    uc.mem_map(code_page, 0x1000, UC_PROT_ALL)
    uc.mem_write(code_page, code_bytes)
    uc.mem_map(STACK_BASE, 0x2000, UC_PROT_ALL)
    rsp = STACK_BASE + 0x1000
    cases = []
    for counter in range(20):
        uc.mem_write(rsp + 0x2C, struct.pack("<I", counter))
        uc.mem_write(rsp + 0x30, b"\0" * 8)
        uc.reg_write(UC_X86_REG_RSP, rsp)
        uc.emu_start(START, END, count=32)
        lo = struct.unpack("<I", uc.mem_read(rsp + 0x34, 4))[0]
        hi = struct.unpack("<I", uc.mem_read(rsp + 0x30, 4))[0]
        cases.append({
            "counter": counter,
            "expected_lo": 10 * counter + 1,
            "actual_lo": lo,
            "expected_hi": 10 * counter + 10,
            "actual_hi": hi,
            "matches": lo == 10 * counter + 1 and hi == 10 * counter + 10,
        })

    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    disassembly = [{"va": hex(ins.address), "bytes": ins.bytes.hex(),
                    "mnemonic": ins.mnemonic, "operands": ins.op_str}
                   for ins in md.disasm(snippet, START)]
    return {
        "script": "scripts/b43_crrp_unicorn.py",
        "input": "input/editor.exe",
        "input_sha256": image_hash,
        "evidence_scope": "L3 source bytes + isolated instruction emulation; not a live editor/game run",
        "va_start": hex(START),
        "va_end_exclusive": hex(END),
        "snippet_sha256": code_hash,
        "instruction_count": len(disassembly),
        "disassembly": disassembly,
        "mapped_memory": {
            "code_page": hex(code_page), "code_page_size": 0x1000,
            "scratch_stack": hex(STACK_BASE), "scratch_stack_size": 0x2000,
            "external_calls": 0,
        },
        "cases": cases,
        "case_count": len(cases),
        "matched_count": sum(c["matches"] for c in cases),
        "status": "pass" if all(c["matches"] for c in cases) else "fail",
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--json", default=str(OUT_DEFAULT),
                    help="workspace JSON output (default: reports/editor_schema/enum_crrp_unicorn.json)")
    args = ap.parse_args(argv)
    try:
        if not PE_PATH.is_file():
            raise FileNotFoundError(PE_PATH)
        result = execute_cases(PE_PATH)
        out = Path(args.json)
        if not out.is_absolute():
            out = ROOT / out
        out = out.resolve()
        if not out.is_relative_to(ROOT):
            raise ValueError("--json must stay within the workspace")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, indent=2), encoding="utf-8")
        print(f"{result['status']}: {result['matched_count']}/{result['case_count']} cases; "
              f"VA {result['va_start']}..{result['va_end_exclusive']}; wrote {out}")
        return 0 if result["status"] == "pass" else 1
    except (OSError, ValueError, ImportError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
