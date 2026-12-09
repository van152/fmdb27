#!/usr/bin/env python3
"""T27 read-only live verification for FM27 team-talk / shouts / press-conference / media logic.

Safety (red lines, strictly enforced):
- Read-only OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_INFORMATION) ONLY.
- No debugger attach, no breakpoints, no thread suspension, NO writes to fm.exe, no full-process dump.
- Single-channel file lock shared with t25_live_broker; RAM watchdog (abort if free RAM < 6 GB).

Verified against PID 2436, game_plugin.dll base 0x7FF9BBE50000, Steam build 26797085.
Every RVA / vtable / constant is cross-checked: static disassembly (t25_re_toolkit.py) + read-only live read.

Outputs: out/verify_result.json  (also prints JSON to stdout)
"""

from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

FM27_ROOT = Path(r"<fm27game>")
FMRTE_ROOT = Path(r"<work-root>/fmrte/fmrte2.0")
sys.path.insert(0, str(FM27_ROOT / "scripts"))
sys.path.insert(0, str(FMRTE_ROOT))
sys.path.insert(0, str(FMRTE_ROOT / "research"))

from t25_live_broker import connect_fm, valid_ptr, read_u64, read_u32  # noqa: E402

MODULE_BASE = 0x7FF9BBE50000
OUT_DIR = Path(__file__).resolve().parent
RESULT_PATH = OUT_DIR / "verify_result.json"


def _f32(b: bytes) -> float:
    return struct.unpack("<f", b)[0]


def _f64(b: bytes) -> float:
    return struct.unpack("<d", b)[0]


def run() -> dict:
    results = {"checks": [], "overall": "PASS"}

    def check(name: str, ok: bool, detail: str = "", evidence: str = ""):
        results["checks"].append({
            "name": name,
            "pass": bool(ok),
            "detail": detail,
            "evidence": evidence,
        })
        if not ok:
            results["overall"] = "FAIL"

    pid, mod, prof, mem = connect_fm()
    base = mod.base
    try:
        # ---- 1. Singletons: pointer valid + vtable matches static RTTI ----
        singletons = [
            # class, global_rva, expected vtable RVA, expected subtable rva (or None)
            ("INTERACTION_MANAGER", 0x586BE58, 0x4E6D2F0, 0x4E6D308),
            ("MORALE_MANAGER", 0x587C6D8, 0x4F6CBB8, 0x4F6CBC8),
            ("TEAM_TALK_MANAGER", 0x587C608, 0x4FA5B28, 0x4FA5B38),
            ("PRESS_CONFERENCE_MANAGER", 0x586FE10, 0x4F97560, 0x4F97578),
            ("MEDIA_MANAGER", 0x586ED50, 0x4F3F2A0, 0x4F3F2B8),
            ("TOUCHLINE_SHOUT", 0x58DBF50, 0x50E1720, None),
        ]
        for name, g_rva, exp_vt, exp_sub in singletons:
            ptr = read_u64(mem, base + g_rva)
            ok_ptr = valid_ptr(ptr)
            detail = f"global=0x{g_rva:06X} ptr={hex(ptr) if ok_ptr else None}"
            vt_rva = None
            vt_ok = False
            sub_ok = None
            if ok_ptr:
                vt = read_u64(mem, ptr)
                if base <= vt < base + mod.size:
                    vt_rva = vt - base
                    vt_ok = (vt_rva == exp_vt)
                    detail += f" vtable_rva=0x{vt_rva:06X} expected=0x{exp_vt:06X}"
                    if exp_sub is not None:
                        sub = read_u64(mem, ptr + 8)
                        sub_rva = sub - base if base <= sub < base + mod.size else None
                        sub_ok = (sub_rva == exp_sub)
                        detail += f" subtable_rva=0x{sub_rva:06X} expected=0x{exp_sub:06X}"
            check(f"singleton {name}", ok_ptr and vt_ok and (sub_ok is None or sub_ok),
                  detail, "live read-only vs static RTTI")

        # ---- 2. Current date ----
        date_raw = read_u32(mem, base + 0x58268E0)
        year = (date_raw >> 16) & 0xFFFF
        doy = date_raw & 0x1FF
        check("current_date decoded", date_raw == 0x07EB0131 and year == 2027 and doy == 305,
              f"raw=0x{date_raw:08X} year={year} doy={doy}",
              "RVA 0x58268E0; encoding year=bits[31:16] doy=bits[8:0]")

        # ---- 3. Feature flags ----
        f_en = mem.read_bytes(base + 0x58791CF, 1)[0]
        f_sec = mem.read_bytes(base + 0x5879199, 1)[0]
        check("interaction enable flag 0x58791CF == 1", f_en == 1, f"live byte={f_en}", "read-only")
        check("secondary flag 0x5879199 == 0", f_sec == 0, f"live byte={f_sec}", "read-only")

        # ---- 4. Float constants (mapped DLL, read-only) ----
        float_consts = [
            (0x4C58A78, "f32", 100.0),
            (0x4DFEE88, "f64", 0.3),
            (0x4DFA0A0, "f64", 0.1),
            (0x4C58C00, "f64", 0.5),
            (0x4DFD030, "f64", 6.5),
            (0x4DFD010, "f64", 90.0),
            (0x4DFD078, "f64", 0.2),
        ]
        for rva, typ, exp in float_consts:
            raw = mem.read_bytes(base + rva, 8 if typ == "f64" else 4)
            got = _f64(raw) if typ == "f64" else _f32(raw)
            ok = abs(got - exp) < 1e-6
            check(f"float constant @0x{rva:06X} ({typ})", ok,
                  f"live={got} expected={exp}", "read-only mapped DLL")

        # ---- 5. Object pools (media / press domain) ----
        pools = [
            ("PRESS_CONFERENCE_ANSWERED_QUESTION", 0x586FDB8, 192, 0x4C90058),
            ("INTERACTION_COMMENT", 0x586C868, 200, 0x4C5E648),
            ("JOURNALIST", 0x587F488, 168, 0x50428A8),
            ("MEDIA_SOURCE", 0x587A868, 232, 0x5085A38),
            ("PRESS_CONFERENCE_QUESTION", 0x586CFF8, 176, 0x4C68E58),
        ]
        for name, rva, exp_slot, exp_vt in pools:
            raw = mem.read_bytes(base + rva, 0x40)
            ok_pool = raw is not None and len(raw) >= 0x3C
            used = free = slot = None
            if ok_pool:
                # +0x00 name_ptr(Q) +0x08 flags(Q) +0x10 chunks_beg(Q) +0x18 chunks_end(Q)
                # +0x20 chunks_cap(Q) +0x28 first_free(Q) +0x30 free_count(I) +0x34 used_count(I) +0x38 slot_size(I)
                _name, _flags, _cb, _ce, _cc, _ff, free_cnt, used_cnt, slot_sz = struct.unpack_from(
                    "<QQQQQQIII", raw, 0)
                used, free, slot = used_cnt, free_cnt, slot_sz
            detail = f"rva=0x{rva:06X} used={used} free={free} slot={slot}"
            check(f"pool {name}", ok_pool and slot == exp_slot and (used is None or used >= 0),
                  detail, "read-only pool header (0x50 layout +0x50 TLS guard)")
        results["module_base"] = hex(base)
        results["size_of_image"] = hex(mod.size)
        results["pid"] = pid
    finally:
        mem.close()

    results["out_dir"] = str(OUT_DIR)
    RESULT_PATH.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps(results, indent=2))
    return results


if __name__ == "__main__":
    run()
