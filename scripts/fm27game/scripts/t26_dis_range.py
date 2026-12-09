#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从包含目标地址的函数起始处顺序反汇编，正确对齐指令边界，打印 [start,end] 范围。"""
from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from t25_re_toolkit import PluginToolkit
import capstone

start_rva = int(sys.argv[1], 0)
end_rva = int(sys.argv[2], 0)
tk = PluginToolkit()
fn = tk.find_func(start_rva)
fnstart = fn[0] if fn else start_rva
fnend = fn[1] if fn else end_rva
code = tk.read_rva(fnstart, min(fnend - fnstart, 0x40000))
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
md.detail = True
for ins in md.disasm(code, tk.image_base + fnstart):
    rva = ins.address - tk.image_base
    if rva > end_rva:
        break
    if rva < start_rva:
        continue
    note = ""
    if ins.mnemonic in ("call", "jmp") and ins.op_str.startswith("0x"):
        try:
            t = int(ins.op_str, 16) - tk.image_base
            note = f" ; -> 0x{t:08X}"
        except ValueError:
            pass
    elif "rip" in ins.op_str:
        import re
        m = re.search(r"rip\s*([+-])\s*0x([0-9a-fA-F]+)", ins.op_str)
        if m:
            sign = 1 if m.group(1) == "+" else -1
            disp = int(m.group(2), 16) * sign
            trva = (ins.address + ins.size + disp) - tk.image_base
            note = f" ; [0x{trva:08X}] {tk.annotate_rip(trva)}"
    print(f"0x{rva:08X}: {ins.mnemonic:<10} {ins.op_str}{note}")
tk.close()
