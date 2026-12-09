#!/usr/bin/env python3
"""T27 完整虚表枚举 + 关键函数反汇编（不受 is_exec_rva 段标志限制，仅按镜像范围收敛）。"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from t25_re_toolkit import PluginToolkit  # noqa: E402

DLL = Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll")
tk = PluginToolkit(DLL)
BASE = tk.image_base
SIZE = tk.size_of_image

VTABLES = {
    "MATCH_PLAYER_RATINGS_MANAGER": 0x50E0DA8,
    "MATCH_MOMENTUM_MANAGER": 0x4F81D88,
    "XG_SHOT_DATA": 0x4F94388,
    "MATCH_OOP_SCORING_PROVIDER": 0x512E1D0,
    "MATCH_WEIGHTS_PROVIDER": 0x50AAD60,
    "MATCH_MOVEMENT_DIRECTOR": 0x520E138,
}


def sec_name_of(rva):
    for s in tk.secs:
        if s["va"] <= rva < s["va"] + max(s["vsz"], s["rsz"]):
            return s["name"]
    return "?"


def enum_vtable_full(vt_rva, max_entries=64):
    off = tk.rva2off(vt_rva)
    if off is None:
        return []
    entries = []
    for k in range(max_entries):
        boff = off + k * 8
        if boff + 8 > len(tk.mm):
            break
        q = struct.unpack_from("<Q", tk.mm, boff)[0]
        r = q - BASE
        if q == 0:
            entries.append({"idx": k, "vfunc_va": "0x0", "vfunc_rva": None, "sec": "NULL", "note": "NULL"})
            continue
        if r < 0 or r >= SIZE:
            entries.append({"idx": k, "vfunc_va": hex(q), "vfunc_rva": None, "sec": "OUTSIDE", "note": "outside image"})
            break
        entries.append({"idx": k, "vfunc_va": hex(q), "vfunc_rva": hex(r), "sec": sec_name_of(r), "note": ""})
    return entries


def main():
    for name, vt_rva in VTABLES.items():
        ents = enum_vtable_full(vt_rva)
        print(f"\n=== {name} @ 0x{vt_rva:08X} ({len(ents)} entries) ===")
        for e in ents:
            print(f"  [{e['idx']:2d}] {e['vfunc_va']}  rva={e['vfunc_rva']}  sec={e['sec']} {e['note']}")

    tk.close()


if __name__ == "__main__":
    main()
