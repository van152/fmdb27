#!/usr/bin/env python3
"""T27 扩展引用搜索：在可执行段中查找目标 RVA 的直接引用（RIP-relative / mov rax,imm64 / 绝对地址），
并枚举给定 vtable RVA 的全部 vfunc（沿用 t25_re_toolkit 的 pdata/段解析）。"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from t25_re_toolkit import PluginToolkit  # noqa: E402

DLL = Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll")
tk = PluginToolkit(DLL)
BASE = tk.image_base

TARGETS = {
    0x4DFB3D4: "Calculated performance rating",
    0x4F7E05A: "xg_map",
    0x4F7E061: "xg_table",
    0x4F7E06A: "momentum",
    0x4F81C9F: "?momentum_weightings_data",
    0x4F81CE9: "MOMENTUM",
    0x4F81F99: "maximise_tactical_understanding",
}


def func_containing(rva):
    fn = tk.find_func(rva)
    return (hex(fn[0]), hex(fn[1]), hex(fn[1] - fn[0])) if fn else (None, None, None)


def scan_abs_imm64(target_rva):
    """查找 mov rax, imm64 (48 B8 <va LE>) 其中 va == BASE + target_rva，范围限 .xtext + .tls$"""
    target_va = BASE + target_rva
    pat = struct.pack("<Q", target_va)
    results = []
    for sec_name in (".xtext", ".tls$", ".xcode"):
        sec = next((s for s in tk.secs if s["name"] == sec_name), None)
        if not sec:
            continue
        buf = tk.mm[sec["rp"] : sec["rp"] + sec["rsz"]]
        base_va = sec["va"]
        pos = 0
        while True:
            pos = buf.find(pat, pos)
            if pos < 0:
                break
            # 回溯确认前面是 48 B8
            if pos >= 2 and buf[pos - 2] == 0x48 and buf[pos - 1] == 0xB8:
                site_va = base_va + pos - 2
                fn = func_containing(site_va - BASE)
                results.append(
                    {
                        "site_va": hex(site_va),
                        "site_rva": hex(site_va - BASE),
                        "loaded_va": hex(target_va),
                        "func_beg": fn[0],
                        "func_end": fn[1],
                        "section": sec_name,
                    }
                )
                if len(results) >= 40:
                    break
            pos += 1
    return results


def scan_rip32(target_rva):
    """重扫 RIP-relative 4-byte disp（所有标记 EXEC 的段）"""
    results = []
    import numpy as np
    for sec in tk.secs:
        if not (sec["chars"] & 0x20000000) or sec["rsz"] == 0:
            continue
        buf = tk.mm[sec["rp"] : sec["rp"] + sec["rsz"]]
        base_va = sec["va"]
        n = len(buf)
        arr = np.frombuffer(buf, dtype=np.uint8)
        for align in range(4):
            end = n - ((n - align) % 4)
            if end <= align:
                continue
            vals = np.frombuffer(buf, dtype="<i4", offset=align, count=(end - align) // 4)
            idxs = np.arange(align, end, 4, dtype=np.int64)
            matches = np.nonzero(vals.astype(np.int64) + base_va + idxs + 4 == target_rva)[0]
            for m in matches:
                off = int(idxs[m])
                if off >= 2 and (buf[off - 1] & 0xC7) == 0x05:
                    site = base_va + off - 3
                    fn = func_containing(site - BASE)
                    results.append(
                        {
                            "site_va": hex(site),
                            "site_rva": hex(site - BASE),
                            "target_rva": hex(target_rva),
                            "func_beg": fn[0],
                            "func_end": fn[1],
                            "section": sec["name"],
                        }
                    )
    return results


def enum_vtable_vfuncs(vt_rva, max_vfuncs=40):
    """沿用 resolve_vtable 的思路：按 td_rva 模式定位 vtable 列表，读取 vfunc"""
    # 直接：vtable 结构 [0]=vfptr(指向 col? 在MSVC中 vtable[0]=0, vtable[1]=offset..., 实际这里按 t25 逻辑)
    # t25 resolve_vtable 找到的 vt_rva 指向 vtable 数据区 (col_rva+8)。更简单：直接读 vt_rva 处的 8 项指针
    out = []
    off = tk.rva2off(vt_rva)
    if off is None:
        return out
    # vtable 条目：前两个 qword 通常为 0 / offset，随后是 vfunc 地址（VA，含 ASLR 基址）
    for k in range(max_vfuncs):
        boff = off + k * 8
        if boff + 8 > len(tk.mm):
            break
        q = struct.unpack_from("<Q", tk.mm, boff)[0]
        r = q - BASE
        if tk.is_exec_rva(r):
            out.append({"idx": k, "vfunc_va": hex(q), "vfunc_rva": hex(r)})
        else:
            # 可能是非函数指针（offset/toDisp），停止或继续看
            if q == 0 and k == 0:
                continue
            break
    return out


def main():
    print("=== 1) 各字符串 RVA 的引用搜索 ===")
    for rva, name in TARGETS.items():
        print(f"\n--- {name} @ 0x{rva:08X} (VA 0x{BASE + rva:08X}) ---")
        rip = scan_rip32(rva)
        imm = scan_abs_imm64(rva)
        if not rip and not imm:
            print("  [未发现直接代码引用]")
        for h in rip:
            print(f"  [RIP-rel] site={h['site_va']} rva={h['site_rva']} func={h['func_beg']}..{h['func_end']} sec={h['section']}")
        for h in imm:
            print(f"  [mov rax,imm64] site={h['site_va']} rva={h['site_rva']} func={h['func_beg']}..{h['func_end']} sec={h['section']}")

    print("\n\n=== 2) 虚表 vfunc 枚举 ===")
    for vt_name, vt_rva in [
        ("MATCH_PLAYER_RATINGS_MANAGER", 0x50E0DA8),
        ("MATCH_MOMENTUM_MANAGER", 0x4F81D88),
        ("XG_SHOT_DATA", 0x4F94388),
        ("MATCH_OOP_SCORING_PROVIDER", 0x512E1D0),
        ("MATCH_WEIGHTS_PROVIDER", 0x50AAD60),
        ("MATCH_MOVEMENT_DIRECTOR", 0x520E138),
    ]:
        vfuncs = enum_vtable_vfuncs(vt_rva)
        print(f"\n{vt_name} @ 0x{vt_rva:08X} ({len(vfuncs)} vfuncs):")
        for vf in vfuncs:
            print(f"  [{vf['idx']:2d}] {vf['vfunc_va']}  rva={vf['vfunc_rva']}")

    tk.close()


if __name__ == "__main__":
    main()
