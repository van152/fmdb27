#!/usr/bin/env python3
"""T29: read-only live disassembly at 0xA15D83 / 0xA15F29 (claimed per-kind switch
sites reading movzx word ptr [r9+6]), plus precise jump-table target computation
for the 0xA159B0 dispatch (lea rsi,[rip+disp]; movsxd r11,[rsi+r11*4]; add r11,rsi;
jmp r11)."""
import sys, struct
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib"))
from capstone import Cs, CS_ARCH_X86, CS_MODE_64, CsError
import t25_live_broker as broker

PID = 2436
BASE = 0x7FF9BBE50000
MOD_SIZE = 0x1849A000


def read(rva, size):
    with broker.FileLock(broker.LOCK_PATH):
        pid, mod, prof, mem = broker.connect_fm(PID)
        try:
            return mem.read_bytes(mod.base + rva, size)
        finally:
            mem.close()


def disasm(buf, start_va):
    md = Cs(CS_ARCH_X86, CS_MODE_64); md.detail = True
    pos = 0; addr = start_va; rows = []
    while pos < len(buf):
        try:
            ins = next(md.disasm(buf[pos:], addr))
            rows.append(("INS", ins)); pos += ins.size; addr += ins.size
        except (CsError, StopIteration):
            rows.append(("RAW", addr, buf[pos])); pos += 1; addr += 1
    return rows


def dump_region(name, rva, size):
    buf = read(rva, size)
    if not buf:
        print(f"{name}: READ FAILED"); return
    print(f"\n########## {name} @ RVA {rva:#x} (VA {BASE+rva:#x}) size {size} ##########")
    for item in disasm(buf, BASE + rva):
        if item[0] == "RAW":
            print(f"{item[1]:08X}  --  {item[2]:02x}  (raw)")
            continue
        ins = item[1]
        op = ins.op_str.lower()
        mark = ""
        if ("movzx" in ins.mnemonic or "movsx" in ins.mnemonic) and "word ptr" in op:
            mark = "  <-- 16-bit read (kind?)"
        if ins.mnemonic == "jmp" and "qword ptr" in op:
            mark = "  <-- indirect jmp"
        if ins.mnemonic == "lea" and "rip" in op:
            mark = "  <-- RIP ref"
        print(f"{ins.address:08X}  {ins.size:2d}  {ins.bytes.hex():24}  {ins.mnemonic:10} {ins.op_str}{mark}")


def s32(u):
    return u - (1 << 32) if u & (1 << 31) else u


def main():
    # Jump table for 0xA159B0: lea rsi,[rip+0x043c64eb] at VA base+0xA159E6 (next rip base+0xA159ED)
    lea_va = BASE + 0xA159E6
    table_base_va = lea_va + 0x043C64EB
    table_base_rva = table_base_va - BASE
    print(f"[jt] lea at {lea_va:#x}, table_base_va={table_base_va:#x} (RVA {table_base_rva:#x})")
    jt_buf = read(table_base_rva, 26 * 4)
    if jt_buf and len(jt_buf) == 26 * 4:
        entries = struct.unpack("<26I", jt_buf)
        print(f"[jt] 26 entries (target RVA = table_base_rva + sign32(entry)):")
        for i, e in enumerate(entries):
            tgt_rva = table_base_rva + s32(e)
            inmod = 0 <= tgt_rva < MOD_SIZE
            print(f"  kind {i:2d}: entry={e:#010x} ({s32(e):+d}) -> target RVA {tgt_rva:#x} {'in-module' if inmod else 'OUTSIDE'}")

    dump_region("site_0xA15D83", 0xA15D83, 0x260)
    dump_region("site_0xA15F29", 0xA15F29, 0x260)


if __name__ == "__main__":
    main()
