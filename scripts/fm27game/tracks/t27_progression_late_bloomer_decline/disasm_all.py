#!/usr/bin/env python3
"""Disassemble the three progression functions (0x03775D70, 0x037757A0, 0x0166BF10)
from the live fm.exe PID 2436, read-only, with RIP-relative float/pointer annotation."""
import sys, struct, re
from pathlib import Path
sys.path.insert(0, r"<fm27game>/scripts")
import capstone
from t25_live_broker import FileLock, LOCK_PATH, connect_fm

PID = 2436
FUNCS = {
    0x03775D70: "progression_core",      # PERSON_PROGRESSION_MANAGER core player progression
    0x037757A0: "late_bloomer",          # Late Bloomer trigger
    0x0166BF10: "age_milestones",        # age milestones / decline
}
READ_LEN = 0x5000
OUT = Path(r"<fm27game>/tracks/t27_progression_late_bloomer_decline/out/disasm_raw.txt")

def annotate(mem, base, ins):
    op = ins.op_str
    if "rip" not in op:
        return ""
    m = re.search(r"\[rip\s*([+-])\s*0x([0-9a-fA-F]+)\]", op)
    if not m:
        return ""
    sign = 1 if m.group(1) == "+" else -1
    disp = int(m.group(2), 16) * sign
    tva = ins.address + ins.size + disp
    trva = tva - base
    parts = [f"[rip{disp:+#x}] -> RVA 0x{trva:08X} (VA 0x{tva:016X})"]
    b = mem.read_bytes(tva, 8) or b""
    if len(b) >= 4:
        u = struct.unpack("<I", b[:4])[0]
        f = struct.unpack("<f", b[:4])[0]
        parts.append(f"u32=0x{u:08X} f32={f:.9g}")
    if len(b) == 8:
        u64 = struct.unpack("<Q", b)[0]
        f64 = struct.unpack("<d", b)[0]
        parts.append(f"u64=0x{u64:016X} f64={f64:.9g} f32_hi={struct.unpack('<f', b[4:8])[0]:.9g}")
        if base <= u64 < base + 0x1849A000:
            parts.append(f"PTR_INTO_MODULE+0x{u64-base:08X}")
    return "  ; " + " | ".join(parts)

def main():
    with FileLock(LOCK_PATH):
        pid, mod, prof, mem = connect_fm(PID)
        base = mod.base
        lines = []
        lines.append(f"; FM27 build 26797085  game_plugin.dll base=0x{base:016X} size=0x{mod.size:08X}")
        lines.append("; Read-only Win32 memory access. No debugger, no breakpoints, no writes, no dump.")
        lines.append("; capstone linear disassembly (functions may be contiguous; 'ret' marks likely end).")
        lines.append("")
        total = 0
        for rva, name in FUNCS.items():
            va = base + rva
            code = mem.read_bytes(va, READ_LEN) or b""
            md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
            md.detail = True
            lines.append(f"===== FUNC {name}  RVA 0x{rva:06X}  VA 0x{va:016X}  read {len(code)}B =====")
            count = 0
            last_ret = None
            for ins in md.disasm(code, va):
                count += 1
                irva = ins.address - base
                ann = annotate(mem, base, ins)
                lines.append(f"0x{irva:06X}: {ins.mnemonic:<10} {ins.op_str}{ann}")
                if ins.mnemonic == "ret":
                    last_ret = count
            lines.append(f"; ----- {name}: {count} instructions, last 'ret' at instruction #{last_ret} -----")
            lines.append("")
            total += count
        mem.close()
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {OUT} ({total} instructions total)")

if __name__ == "__main__":
    main()
