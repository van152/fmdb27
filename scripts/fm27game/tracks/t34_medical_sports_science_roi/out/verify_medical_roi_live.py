#!/usr/bin/env python3
"""Read-only FM27 medical/injury live checks via the approved broker only."""
from __future__ import annotations
import json, os, struct, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BROKER = ROOT / "scripts" / "t25_live_broker.py"
PID = int(os.environ.get("FM27_PID", "29412"))
IMAGE_SIZE = 0x1849A000
EXPECTED_BASE = int(os.environ.get("FM27_MODULE_BASE", "0x7ff9bede0000"), 0)
OUT = Path(__file__).with_name("verify_result.json")


def read(cmd: str, addr: int, size: int) -> tuple[bytes, dict]:
    if not (0 < size <= 0x1000000):
        raise ValueError("broker read exceeds documented 16 MiB single-read limit")
    args = [sys.executable, str(BROKER), "--pid", str(PID), cmd, hex(addr), str(size)]
    p = subprocess.run(args, capture_output=True, text=True, timeout=30)
    if p.returncode:
        raise RuntimeError(f"broker exit {p.returncode}: {p.stderr[-500:]}")
    j = json.loads(p.stdout)
    if "hex" not in j:
        raise RuntimeError(j.get("error", p.stdout[:300]))
    b = bytes.fromhex(j["hex"])
    if len(b) != size:
        raise RuntimeError(f"short read {len(b)}/{size}")
    return b, j


def u16(b, o=0): return struct.unpack_from("<H", b, o)[0]
def u64(b, o=0): return struct.unpack_from("<Q", b, o)[0]
def check(checks, ident, passed, observed, note=None):
    item = {"id": ident, "passed": bool(passed), "observed": observed}
    if note: item["note"] = note
    checks.append(item)


def array_header(rva):
    b, meta = read("read-rva", rva, 24)
    begin, end, cap = struct.unpack("<QQQ", b)
    count = (end - begin) // 8 if end >= begin else -1
    valid = bool(begin and end >= begin and cap >= end and (end - begin) % 8 == 0 and 0 <= count < 1000000)
    return {"begin": begin, "end": end, "capacity": cap, "count": count, "valid": valid, "module_base": int(meta["module_base"], 16)}


def main():
    checks = []
    meta = {"pid": PID, "build": 26797085, "channel": "t25_live_broker read-rva/read-va only", "write_calls": 0,
            "timestamp_utc": datetime.now(timezone.utc).isoformat()}
    try:
        date_b, m = read("read-rva", 0x58268E0, 4)
        date = struct.unpack("<I", date_b)[0]
        base = int(m["module_base"], 16)
        day, year = date & 0x1FF, (date >> 16) & 0xFFFF
        meta.update({"module_base": hex(base), "date_raw": hex(date), "date_year_field": year, "date_day_field": day})
        check(checks, "live_process_module_and_calendar", base == EXPECTED_BASE and 1 <= day <= 366 and 2000 <= year <= 2200,
              {"module_base": hex(base), "expected_base": hex(EXPECTED_BASE), "raw_date": hex(date), "year_field": year, "day_field": day})

        arrays = {}
        for name, rva in (("players",0x587B8B8),("staff",0x587B900),("clubs",0x587BA70)):
            a = array_header(rva); arrays[name] = a
            check(checks, f"{name}_array_structure", a["valid"], {k:(hex(v) if k in ("begin","end","capacity") else v) for k,v in a.items() if k != "module_base"})
        staff_a, club_a, player_a = arrays["staff"], arrays["clubs"], arrays["players"]

        # 40 spread-out live staff records: vtable and raw physiotherapy/sports-science ratings.
        staff_n = staff_a["count"]
        raw_ptrs, _ = read("read-va", staff_a["begin"], min(staff_n, 4000)*8)
        ptr_count = min(staff_n, 4000)
        candidates = sorted(set((i*(ptr_count-1)//39 for i in range(40)))) if ptr_count > 1 else [0]
        vts, bad_attrs, good = [], [], 0
        for i in candidates:
            p = u64(raw_ptrs, i*8)
            if not p: continue
            b, _ = read("read-va", p, 0x1B0)
            vt = u64(b, 0)
            vts.append(vt - base if base <= vt < base + IMAGE_SIZE else None)
            phys, science = b[0x30], b[0x3F]
            if phys > 100 or science > 100: bad_attrs.append({"index":i,"physio":phys,"sports_science":science})
            good += 1
        expected_vts = {0x4EECF08, 0x50EAAE0}
        check(checks, "staff_sample_attribute_and_vtable_sanity", good >= 20 and not bad_attrs and all(v in expected_vts for v in vts),
              {"sampled_nonnull":good,"vtable_rvas":[hex(v) if v is not None else None for v in vts],"invalid_attribute_samples":bad_attrs})

        # Check 32 spread-out club medical department (begin,end,capacity) lists.
        club_ptrs, _ = read("read-va", club_a["begin"], min(club_a["count"], 19064)*8)
        club_n = min(club_a["count"], 19064)
        club_indices = sorted(set(i*(club_n-1)//31 for i in range(32))) if club_n > 1 else [0]
        checked_lists, populated, malformed, member_count = 0, 0, [], 0
        for i in club_indices:
            cp = u64(club_ptrs, i*8)
            if not cp: continue
            cb, _ = read("read-va", cp, 0x80)
            begin, end, cap = struct.unpack_from("<QQQ", cb, 0x60)
            checked_lists += 1
            ok = (begin == end == cap == 0) or (begin != 0 and end >= begin and cap >= end and (end-begin)%8 == 0)
            if not ok: malformed.append({"index":i,"begin":hex(begin),"end":hex(end),"capacity":hex(cap)})
            elif begin != end:
                populated += 1
                cnt = (end-begin)//8; member_count += cnt
                # Validate one member pointer and attribute record, not the whole staff list.
                mp, _ = read("read-va", begin, 8)
                sp = u64(mp)
                if sp:
                    sb, _ = read("read-va", sp, 0x40)
                    if sb[0x30] > 100 or sb[0x3F] > 100:
                        malformed.append({"index":i,"member_attributes":[sb[0x30],sb[0x3F]]})
        check(checks, "club_medical_staff_lists", checked_lists >= 20 and not malformed,
              {"sampled_clubs":checked_lists,"populated_lists":populated,"member_count_across_sample":member_count,"malformed":malformed},
              "Club +0x60 list is statically documented as (begin,end,capacity) pointer triplet.")

        # Injury-manager singleton and player-injury object-pool global are read-only pointer sanity checks.
        mgr_b, _ = read("read-rva", 0x586F868, 8); mgr = u64(mgr_b)
        mgr_data, _ = read("read-va", mgr, 0x20)
        pool_b, _ = read("read-rva", 0x5882148, 16); pool = u64(pool_b)
        check(checks, "injury_manager_and_pool_globals", mgr != 0 and any(mgr_data) and pool != 0,
              {"manager":hex(mgr),"manager_prefix_readable":len(mgr_data),"player_injury_pool_global":hex(pool)})

        # Inspect injury-list headers only for 24 spread-out player entries.
        player_n = player_a["count"]
        player_ptrs, _ = read("read-va", player_a["begin"], min(player_n, 32886)*8)
        pn = min(player_n, 32886)
        p_indices = sorted(set(i*(pn-1)//23 for i in range(24))) if pn > 1 else [0]
        inspected, injured_records, invalid = 0, 0, []
        for i in p_indices:
            pp = u64(player_ptrs, i*8)
            if not pp: continue
            pb, _ = read("read-va", pp, 0x100)
            rec = u64(pb, 0xF8)
            inspected += 1
            if not rec: continue
            rb, _ = read("read-va", rec, 0x40)
            begin, end, cap = struct.unpack_from("<QQQ", rb, 0x18)
            if begin == end == cap == 0: continue
            if not (begin and end >= begin and cap >= end and (end-begin)%8 == 0):
                invalid.append({"player_index":i,"record":hex(rec),"begin":hex(begin),"end":hex(end),"capacity":hex(cap)})
                continue
            if end > begin:
                ib, _ = read("read-va", begin, 0x40)
                longest, shortest = u16(ib,0x28),u16(ib,0x2A)
                if longest <= 10000 and shortest <= 10000:
                    injured_records += 1
                else:
                    invalid.append({"player_index":i,"longest":longest,"shortest":shortest})
        check(checks, "sampled_player_injury_records", inspected >= 20 and not invalid,
              {"players_inspected":inspected,"nonempty_current_injury_records":injured_records,"invalid_records":invalid},
              "Sparse sample; does not establish injury probabilities or recovery-formula accuracy.")

        check(checks, "full_native_roi_formula_closure", False,
              "UNRESOLVED: injury RNG/context, recurrence, injection increment, facilities curve and monetary ROI are not closed; reimplementation intentionally exposes only verified arithmetic primitives.")
    except Exception as e:
        check(checks, "live_read_execution", False, {"error":repr(e)})

    passed = sum(1 for c in checks if c["passed"])
    result = {"all_pass": bool(checks) and passed == len(checks), "checks":checks,
              "summary":{"total":len(checks),"passed":passed,"failed":len(checks)-passed},
              "meta":meta}
    OUT.write_text(json.dumps(result, indent=2, ensure_ascii=False)+"\n", encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result["all_pass"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
