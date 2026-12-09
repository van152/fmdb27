#!/usr/bin/env python3
"""T25 实机只读验证：TACTICS_MANAGER 单例、vtable、球员 +0x100 战术熟悉度记录指针。

安全保证（与 t25_live_broker 一致）：
- 仅 OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_INFORMATION)，只读。
- 不附加调试器、不下断点、不挂起线程、不写内存。
- 通过全局文件锁单通道访问，单次读取不超过 16 MB。
"""
from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

FM27_ROOT = Path(r"<fm27game>")
FMRTE_ROOT = Path(r"<work-root>/fmrte/fmrte2.0")
sys.path.insert(0, str(FMRTE_ROOT))
sys.path.insert(0, str(FMRTE_ROOT / "research"))
sys.path.insert(0, str(FM27_ROOT / "scripts"))

from t25_live_broker import read_live_bytes  # noqa: E402


BASE = 0x7FF9BBE50000


def read_u64(addr: int, is_rva: bool = False) -> int | None:
    r = read_live_bytes(addr, 8, is_rva=is_rva)
    if "hex" not in r:
        return None
    return struct.unpack_from("<Q", bytes.fromhex(r["hex"]), 0)[0]


def main() -> dict:
    result: dict = {
        "pid": 2436,
        "module_base": hex(BASE),
        "tactics_manager": {},
        "players_sample": {"entries": []},
        "assertions": [],
    }

    def check(name: str, ok: bool, detail: str = "") -> None:
        result["assertions"].append({"name": name, "ok": bool(ok), "detail": detail})

    # --- 1. TACTICS_MANAGER 单例 ---
    tm_ptr = read_u64(0x586F940, is_rva=True)
    result["tactics_manager"]["global_rva"] = "0x586F940"
    result["tactics_manager"]["ptr"] = hex(tm_ptr) if tm_ptr else None
    check("tactics_manager_global_readable", tm_ptr is not None,
          f"global 0x586F940 -> {hex(tm_ptr) if tm_ptr else None}")

    tm_vt = None
    tm_vt_rva = None
    if tm_ptr:
        tm_vt = read_u64(tm_ptr, is_rva=False)
        result["tactics_manager"]["vtable_va"] = hex(tm_vt) if tm_vt else None
        if tm_vt and BASE <= tm_vt < BASE + 0x1849A000:
            tm_vt_rva = tm_vt - BASE
            result["tactics_manager"]["vtable_rva"] = hex(tm_vt_rva)
        check("tactics_manager_vtable_rva_0x50369f8",
              tm_vt_rva == 0x50369F8,
              f"vtable_rva={hex(tm_vt_rva) if tm_vt_rva is not None else None} (expect 0x50369F8)")

    # 读对象首 0x40 字节用于布局抽样
    tm_head_hex = None
    if tm_ptr:
        rh = read_live_bytes(tm_ptr, 0x40, is_rva=False)
        tm_head_hex = rh.get("hex")
        result["tactics_manager"]["head_hex"] = tm_head_hex

    # --- 2. 球员数组 + +0x100 记录指针（抽样前若干个） ---
    pair = read_live_bytes(0x587B8B8, 16, is_rva=True)
    players_beg = players_end = players_cnt = 0
    if "hex" in pair:
        players_beg, players_end = struct.unpack_from("<QQ", bytes.fromhex(pair["hex"]), 0)
        players_cnt = (players_end - players_beg) // 8 if players_end >= players_beg else 0
    result["players_sample"]["array_rva"] = "0x587B8B8"
    result["players_sample"]["array_beg"] = hex(players_beg)
    result["players_sample"]["array_end"] = hex(players_end)
    result["players_sample"]["count"] = players_cnt
    check("players_array_readable", players_cnt > 0, f"count={players_cnt}")

    sampled = 0
    with_record = 0
    without_record = 0
    if players_cnt > 0 and players_beg:
        step = max(1, players_cnt // 25)
        ptrs_raw = read_live_bytes(players_beg, players_cnt * 8, is_rva=False)
        ptrs = struct.unpack(f"<{players_cnt}Q", bytes.fromhex(ptrs_raw["hex"])) if "hex" in ptrs_raw else ()
        for idx in range(0, players_cnt, step):
            if sampled >= 25:
                break
            ptr = ptrs[idx] if idx < len(ptrs) else 0
            if not ptr:
                continue
            rec_ptr = read_u64(ptr + 0x100, is_rva=False)
            pvt = read_u64(ptr, is_rva=False)
            pvt_rva = (pvt - BASE) if (pvt and BASE <= pvt < BASE + 0x1849A000) else None
            rec = {
                "idx": idx,
                "ptr": hex(ptr),
                "vtable_rva": hex(pvt_rva) if pvt_rva is not None else None,
                "plus_0x100_record_ptr": hex(rec_ptr) if rec_ptr else None,
                "has_record": bool(rec_ptr),
            }
            result["players_sample"]["entries"].append(rec)
            sampled += 1
            if rec_ptr:
                with_record += 1
            else:
                without_record += 1

    result["players_sample"]["sampled"] = sampled
    result["players_sample"]["with_record"] = with_record
    result["players_sample"]["without_record"] = without_record
    check("player_plus_0x100_record_readable", sampled > 0,
          f"sampled={sampled}, with_record={with_record}, without_record={without_record}")

    # --- 3. 全局断言汇总 ---
    all_ok = all(a["ok"] for a in result["assertions"])
    result["all_assertions_passed"] = bool(all_ok)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return result


if __name__ == "__main__":
    main()
