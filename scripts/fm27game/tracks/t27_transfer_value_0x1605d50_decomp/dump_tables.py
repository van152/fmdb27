#!/usr/bin/env python3
"""Dump float constant tables referenced by 0x1605D50 (in-dll data)."""
import sys, struct
sys.path.insert(0, "<fm27game>/scripts")
from t25_re_toolkit import PluginToolkit
from pathlib import Path

tk = PluginToolkit(Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll"))

tables = [
    0x04C83E10, 0x04C58C08, 0x04DE7E80, 0x04C5BFE0, 0x04C58A74, 0x04C58A78,
    0x04C609A4, 0x04C5D400, 0x04DE7E88, 0x04C594D0,
    0x04DFD078, 0x04DFD140, 0x04DFD040, 0x04DFF070,
    0x04E85A50, 0x04E85A54, 0x04E85A5C, 0x04E85A60, 0x04E85A64, 0x04E85A68, 0x04E85A6C,
    0x04DDA24C, 0x04C8E4E8, 0x04CB2508, 0x04C91078, 0x04CA58E0, 0x04C58BBC,
    0x04DE54E0, 0x04DE5510, 0x04DE5530, 0x04C579A0, 0x04C579B0,
]

def f32s(off, n):
    raw = tk.read_rva(off, n*4)
    return struct.unpack(f"<{n}f", raw)

def f64s(off, n):
    raw = tk.read_rva(off, n*8)
    return struct.unpack(f"<{n}d", raw)

for t in tables:
    print(f"\n===== table @ 0x{t:08X} =====")
    # try f32 window
    try:
        vals = f32s(t-16, 16)  # 4 before + target + 11 after roughly
        # print target-centered: show -4..+12
        print(" f32 (idx -4..11):")
        for i, v in enumerate(vals):
            tag = "  <TARGET>" if i == 4 else ""
            print(f"    [{i-4:+d}] 0x{t+(i-4)*4:08X}: {v:.8g}{tag}")
    except Exception as e:
        print("  f32 err", e)
    # if qword-double usage (dfd tables) print doubles too
    if t in (0x04DFD078, 0x04DFD140, 0x04DFD040):
        try:
            dv = f64s(t, 4)
            print(" f64:", [f"{d:.8g}" for d in dv])
        except Exception as e:
            print("  f64 err", e)
    if t == 0x04DFF070:
        try:
            v = f32s(t, 4)
            print(" xmmword (4 f32):", [f"{x:.8g}" for x in v])
        except Exception as e:
            print("  xmm err", e)

tk.close()
