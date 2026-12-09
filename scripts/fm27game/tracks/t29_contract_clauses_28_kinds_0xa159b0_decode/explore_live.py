#!/usr/bin/env python3
"""T29: read-only live disassembly of game_plugin.dll clause dispatch @ 0xA159B0.
Reads bytes via t25_live_broker (read_only handle, no debugger), then capstone.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib"))
from capstone import Cs, CS_ARCH_X86, CS_MODE_64, CsError
import t25_live_broker as broker

PID = 2436
RVA = 0xA159B0
SIZE = 0x2000


def main():
    with broker.FileLock(broker.LOCK_PATH):
        pid, mod, prof, mem = broker.connect_fm(PID)
        try:
            raw = mem.read_bytes(mod.base + RVA, SIZE)
            if not raw:
                print("READ FAILED"); return
            base = mod.base
            print(f"read {len(raw)} bytes at {hex(base + RVA)} (build={prof.get('name')})")
        finally:
            mem.close()

    md = Cs(CS_ARCH_X86, CS_MODE_64); md.detail = True
    data = raw
    addr = base + RVA
    pos = 0
    insns = []
    while pos < len(data):
        try:
            ins = next(md.disasm(data[pos:], addr))
            insns.append(("INS", ins)); pos += ins.size; addr += ins.size
        except (CsError, StopIteration):
            insns.append(("RAW", addr, data[pos])); pos += 1; addr += 1

    for item in insns:
        if item[0] == "RAW":
            print(f"{item[1]:08X}  --  {item[2]:02x}  (raw)")
            continue
        ins = item[1]
        op = ins.op_str.lower()
        mark = ""
        if ("movzx" in ins.mnemonic or "movsx" in ins.mnemonic) and "word ptr" in op:
            mark = "  <-- 16-bit read (kind?)"
        if ins.mnemonic == "jmp" and "qword ptr" in op:
            mark = "  <-- indirect jmp / switch dispatch"
        if ins.mnemonic == "lea" and "rip" in op:
            mark = "  <-- RIP ref"
        print(f"{ins.address:08X}  {ins.size:2d}  {ins.bytes.hex():24}  {ins.mnemonic:10} {ins.op_str}{mark}")


if __name__ == "__main__":
    main()
