#!/usr/bin/env python3
"""T26 read-only live verification: singleton vtables + TSF factor table + club array sampling."""
from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

HERE = Path(__file__).parent
FM27 = HERE.parent.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(FM27 / "runtime" / "live_t25"))
sys.path.insert(0, str(FM27 / "scripts"))
sys.path.insert(0, str(Path(r"<work-root>/fmrte/fmrte2.0")))
sys.path.insert(0, str(Path(r"<work-root>/fmrte/fmrte2.0/research")))

from t25_live_broker import FileLock, connect_fm, LOCK_PATH, valid_ptr  # noqa: E402

# (name, global_rva, expect_vtable_rva)
SINGLETONS = [
    ("MANAGER_MANAGER", 0x587C6E8, 0x4F240F8),
    ("TACTICS_MANAGER", 0x586F940, 0x50369F8),
    ("TACTIC_SERVER", 0x587C588, 0x4DFC5E0),
    ("TRANSFER_MANAGER_A", 0x586B520, 0x4DFF2F8),
    ("TRANSFER_MANAGER_B", 0x586CA40, 0x4DFF338),
    ("MATCHDAY_MANAGER", 0x586B518, 0x4DFD180),
    ("FINANCE_MANAGER", 0x587C600, 0x4EF65F0),
    ("PLAYER_INSTRUCTIONS_MANAGER", 0x587C560, 0x5095750),
    ("TEAM_BLEND_MANAGER", 0x587C548, 0x5094F48),
    ("SCOUT_MANAGER", 0x586CDD8, 0x4F8A4F8),
    ("AGENT_MANAGER", 0x587C6D0, 0x4DFC6C0),
    ("CONTRACT_MANAGER", 0x586C740, 0x4EF4A88),
    ("MORALE_MANAGER", 0x587C6D8, 0x4F6CBB8),
    ("INJURY_MANAGER", 0x586F868, 0x5035848),
]
CLUB_ARRAY_RVA = 0x587BA70
CLUB_VT = 0x4E3C1C8
TSF_TABLE_RVA = 0x50AB468   # qword[40] factor table
CURRENT_DATE_RVA = 0x58268E0


def rd(mem, addr, fmt):
    b = mem.read_bytes(addr, struct.calcsize(fmt))
    if not b or len(b) != struct.calcsize(fmt):
        return None
    return struct.unpack(fmt, b)[0]


def main():
    result = {
        "pid": 2436,
        "module_base": None,
        "size_of_image": None,
        "current_date": None,
        "current_date_rva": hex(CURRENT_DATE_RVA),
        "singletons": [],
        "tsf_table": {"rva": hex(TSF_TABLE_RVA), "entries": None, "ok": None},
        "club_array": {"rva": hex(CLUB_ARRAY_RVA), "count": None, "sampled": [], "ok": None},
        "all_pass": True,
    }
    with FileLock(LOCK_PATH):
        pid, mod, prof, mem = connect_fm(2436)
        base = mod.base
        result["module_base"] = hex(base)
        result["size_of_image"] = hex(mod.size)
        try:
            # current date
            d = rd(mem, base + CURRENT_DATE_RVA, "<I")
            result["current_date"] = d
            result["current_date_hex"] = hex(d) if d is not None else None

            # singletons
            for name, grva, exp_vt in SINGLETONS:
                entry = {"name": name, "global_rva": hex(grva),
                         "expect_vtable_rva": hex(exp_vt)}
                ptr = rd(mem, base + grva, "<Q")
                entry["object_ptr"] = hex(ptr) if ptr else None
                ok = False
                vt_rva = None
                if ptr and valid_ptr(ptr):
                    vt = rd(mem, ptr, "<Q")
                    if vt is not None and base <= vt < base + mod.size:
                        vt_rva = vt - base
                        entry["vtable_rva_live"] = hex(vt_rva)
                        ok = (vt_rva == exp_vt)
                    else:
                        entry["vtable_rva_live"] = hex(vt)
                entry["pass"] = ok
                if not ok:
                    result["all_pass"] = False
                result["singletons"].append(entry)

            # TSF factor table: 40 qwords
            raw = mem.read_bytes(base + TSF_TABLE_RVA, 40 * 8)
            vals = []
            if raw and len(raw) == 40 * 8:
                vals = list(struct.unpack("<40Q", raw))
            result["tsf_table"]["entries"] = [hex(v) for v in vals]
            result["tsf_table"]["ok"] = (len(vals) == 40)
            if not result["tsf_table"]["ok"]:
                result["all_pass"] = False

            # club array sampling
            beg = rd(mem, base + CLUB_ARRAY_RVA, "<Q")
            end = rd(mem, base + CLUB_ARRAY_RVA + 8, "<Q")
            cnt = (end - beg) // 8 if (beg and end and end >= beg) else 0
            result["club_array"]["beg"] = hex(beg) if beg else None
            result["club_array"]["end"] = hex(end) if end else None
            result["club_array"]["count"] = cnt
            sampled = []
            if cnt > 0:
                n = min(cnt, 400)
                allptrs = struct.unpack(f"<{n}Q", mem.read_bytes(beg, n * 8))
                step = max(1, n // 50)
                for idx in list(range(0, n, step)):
                    cp = allptrs[idx]
                    if not valid_ptr(cp):
                        continue
                    ch = mem.read_bytes(cp, 0x160)
                    if not ch or len(ch) < 0x160:
                        continue
                    vt = struct.unpack_from("<Q", ch, 0)[0]
                    vt_rva = vt - base if base <= vt < base + mod.size else -1
                    uid = struct.unpack_from("<I", ch, 0x0C)[0] if len(ch) >= 0x10 else None
                    fin = struct.unpack_from("<Q", ch, 0x150)[0] if len(ch) >= 0x158 else None
                    sampled.append({
                        "idx": idx, "club_ptr": hex(cp), "club_vt_rva": hex(vt_rva) if vt_rva >= 0 else hex(vt),
                        "club_vt_ok": (vt_rva == CLUB_VT), "uid": uid, "finance_ptr": hex(fin) if fin else None})
                    if not (vt_rva == CLUB_VT):
                        result["all_pass"] = False
                    if len(sampled) >= 50:
                        break
            result["club_array"]["sampled"] = sampled
            result["club_array"]["ok"] = all(s["club_vt_ok"] for s in sampled) if sampled else False
            if not result["club_array"]["ok"]:
                result["all_pass"] = False
        finally:
            mem.close()
    print(json.dumps(result, indent=2))
    return result


if __name__ == "__main__":
    main()
