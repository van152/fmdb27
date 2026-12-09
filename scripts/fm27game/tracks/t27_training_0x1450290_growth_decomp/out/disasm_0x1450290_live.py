#!/usr/bin/env python3
"""T27-03: 对实机 fm.exe(PID 2436) 中 game_plugin+0x01450290 做只读逐条反汇编。

只读 OpenProcess，读取 [module_base+0x01450290, +0x1000) 字节，用 capstone 逐条解码，
并把 RIP-relative 操作数解析为实机内存中的 f32/u32/指针，输出带真实地址与常量的反汇编。
不写内存、不挂线程、不下断点。
"""
import json, struct, sys
from pathlib import Path
sys.path.insert(0, r"<fm27game>/scripts")
import capstone
from t25_live_broker import FileLock, LOCK_PATH, connect_fm, read_u32, read_u64, valid_ptr

PID = 2436
RVA_FUNC = 0x01450290
READ_LEN = 0x1000  # 只读前 4KB，足以覆盖函数入口与主干常量引用
OUT = Path(r"<fm27game>/tracks/t27_training_0x1450290_growth_decomp/out/disasm_0x1450290_live.txt")

def annotate(mem, base, ins):
    op = ins.op_str
    if "rip" not in op:
        return ""
    import re
    m = re.search(r"\[rip\s*([+-])\s*0x([0-9a-fA-F]+)\]", op)
    if not m:
        return ""
    sign = 1 if m.group(1) == "+" else -1
    disp = int(m.group(2), 16) * sign
    trva = (ins.address + ins.size + disp) - base
    tva = base + trva
    if not (0x10000 <= tva < 0x7FFFFFFFFFFFFF):
        return f" ; [rip{disp:+#x}] -> 0x{trva:08X}"
    parts = [f"[rip{disp:+#x}] -> RVA 0x{trva:08X} (VA 0x{tva:016X})"]
    b = mem.read_bytes(tva, 8) or b""
    if len(b) == 4:
        u = struct.unpack("<I", b)[0]
        f = struct.unpack("<f", b)[0]
        parts.append(f"u32=0x{u:08X} f32={f:.6g}")
    elif len(b) == 8:
        u64 = struct.unpack("<Q", b)[0]
        f64 = struct.unpack("<d", b)[0]
        f32 = struct.unpack("<f", b[:4])[0]
        parts.append(f"u64=0x{u64:016X} f64={f64:.6g} f32_lo={f32:.6g}")
    # If looks like a pointer into module, note
    if base <= u64 < base + 0x1849A000:
        parts.append(f"ptr_into_module+0x{u64-base:08X}")
    return " " + " | ".join(parts)

def main():
    with FileLock(LOCK_PATH):
        pid, mod, prof, mem = connect_fm(PID)
        try:
            base = mod.base
            va = base + RVA_FUNC
            code = mem.read_bytes(va, READ_LEN) or b""
            md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
            md.detail = True
            lines = [f"; T27 live disasm game_plugin+0x{RVA_FUNC:06X} (VA 0x{va:016X}) base=0x{base:016X} read={len(code)}B",
                     "; safety: read-only Win32 memory, no debugger/breakpoint/write/dump",
                     ""]
            count = 0
            for ins in md.disasm(code, va):
                if count >= 260:
                    lines.append(f"; ... stopped at {count} instructions ...")
                    break
                count += 1
                irva = ins.address - base
                ann = annotate(mem, base, ins)
                lines.append(f"0x{irva:06X}: {ins.mnemonic:<10} {ins.op_str}{ann}")
            OUT.write_text("\n".join(lines), encoding="utf-8")
            print("\n".join(lines[:120]))
            print(f"\n[TOTAL] {count} instructions written to {OUT}")
        finally:
            mem.close()

if __name__ == "__main__":
    main()
