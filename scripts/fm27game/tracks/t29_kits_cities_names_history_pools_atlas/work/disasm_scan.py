#!/usr/bin/env python3
"""Scan target vtable methods for [reg + off] field accesses to recover field offsets."""
import sys, re
sys.path.insert(0, r"<fm27game>/scripts")
sys.path.insert(0, r"<fm27game>/tracks/t25_live_singletons_pools/work")
from t25_re_toolkit import PluginToolkit
import t25s_lib

tk = PluginToolkit()
st = t25s_lib.PluginStatic()


def scan(vt_rva, max_vfuncs=40, max_insns=80):
    vfuncs = st.vfuncs_of(vt_rva, max_vfuncs)
    print(f"VTABLE 0x{vt_rva:08X}: {len(vfuncs)} vfuncs")
    pat = re.compile(r"\[(rcx|rsi|rdi|rdx|rax|rbx|rbp)\s*([+-]\s*0x[0-9a-fA-F]+)\]")
    for k, f in enumerate(vfuncs):
        dis = tk.disasm(f, max_insns)
        offs = set()
        for line in dis.splitlines():
            m = pat.search(line)
            if m:
                offs.add(m.group(2).replace(" ", ""))
        if offs:
            print(f"\n=== vfunc[{k}] 0x{f:08X} field-offs: {sorted(offs)} ===")
            print(dis)
    st.close()
    tk.close()


if __name__ == "__main__":
    target = int(sys.argv[1], 0)
    scan(target)
