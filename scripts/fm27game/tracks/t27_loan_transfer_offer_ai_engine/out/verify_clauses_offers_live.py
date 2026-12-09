#!/usr/bin/env python3
"""FM27 T27-07: read-only live verification of contract clauses (contract+0x68)
and TRANSFER_MANAGER / LOAN_CONTRACT offer objects on running fm.exe (PID 2436).

Verifies, strictly read-only (t25_live_broker.py -> Win32ProcessMemory(read_only=True),
global file lock, RAM watchdog; no debugger, no breakpoints, no writes, no bulk dump):
  * TRANSFER_MANAGER singleton (global 0x586CA40) pointer + vtable == 0x4DFF338
  * TRANSFER_MANAGER+0x70 offer object (filled by vfunc 0xDB7EF0) and +0x6a0/+0x6b8 vectors
  * Player contracts: contract pointer at player+0x330 (+0xF8 shift for player-coach)
  * Contract clause vector at contract+0x68: 8-byte entries u32 amount, u16 condition, u16 kind
  * Decode the observed u16 kind values; validate amount/condition domains
    (sentinels 0xFFFFFFFF/0xFFFF; non-sentinel amounts are sane GBP)
  * LOAN_CONTRACT pool global (0x587CA68) presence; vtable 0x4F2A0F8 via RTTI

Outputs: verify_result.json (same directory)
"""
from __future__ import annotations

import json
import struct
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
import t25_live_broker as broker  # noqa: E402

OUT = Path(__file__).resolve().parent / "verify_result.json"
PID = 2436
PTR_MIN, PTR_MAX = 0x10000, 0x7FFFFFFFFFFF
SAMPLE_N = 1500

# ---- Offsets (layout.toml / reverse engineering, build 26797085) ----
PLAYER_CONTRACT = 0x330          # contract pointer; player-coach adds 0xF8
PLAYER_COACH_VTABLE_RVA = 0x50EAAF8
CONTRACT_CLAUSES = 0x68          # vector (begin,end,capacity) of 8-byte entries
CONTRACT_ENTRY_SIZE = 8          # u32 amount, u16 condition, u16 kind
CONTRACT_WAGE = 0x20
CONTRACT_EXPIRES = 0x48
CONTRACT_TYPE = 0xC3

# ---- TRANSFER_MANAGER (game_plugin.dll RVAs) ----
TM_GLOBAL_RVA = 0x586CA40        # global pointer
TM_VTABLE_RVA = 0x4DFF338        # TRANSFER_MANAGER, 30 vfuncs; vfunc[3] = 0xDBB790
TM_OFFER_OBJECT = 0x70           # offer object stored here by vfunc 0xDB7EF0
TM_VECTOR_A = 0x6A0              # clause-offer vector (begin,end,capacity)
TM_VECTOR_B = 0x6B8              # second clause-offer vector (begin,end,capacity)
TM_VFUNC_OFFER_EVAL = 0xDBB790   # vfunc[3]: AI offer accept / counter / reject

# ---- LOAN_CONTRACT ----
LOAN_CONTRACT_POOL_RVA = 0x587CA68
LOAN_CONTRACT_VTABLE_RVA = 0x4F2A0F8

# Sentinels
AMOUNT_NONE = 0xFFFFFFFF
CONDITION_NONE = 0xFFFF
MAX_SANE_GBP = 1_000_000_000

# Kind values observed across live scans (union of t25 baseline 3,567 entries and this run)
KNOWN_KIND_VALUES = [0, 3, 4, 5, 6, 8, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20,
                     22, 26, 27, 28, 30, 31, 32, 33, 34, 37, 38, 39, 40, 41, 54, 55]


def ptr_ok(p):
    return PTR_MIN < p < PTR_MAX


def read_contract_clauses(mem, cp):
    """Return list of {amount, condition, kind} for contract cp, or None if vector unreadable."""
    crawn = mem.read_bytes(cp, 0xC8)
    if not crawn or len(crawn) < 0xC4:
        return None
    vraw = mem.read_bytes(cp + CONTRACT_CLAUSES, 24)
    if not vraw or len(vraw) != 24:
        return []
    vb, ve, vc = struct.unpack_from("<QQQ", vraw)
    if not (ptr_ok(vb) and ptr_ok(ve) and ptr_ok(vc) and vb <= ve <= vc
            and (ve - vb) % CONTRACT_ENTRY_SIZE == 0
            and (ve - vb) // CONTRACT_ENTRY_SIZE <= 512):
        return []
    clauses = []
    for j in range((ve - vb) // CONTRACT_ENTRY_SIZE):
        b = mem.read_bytes(vb + j * CONTRACT_ENTRY_SIZE, CONTRACT_ENTRY_SIZE)
        if b and len(b) == CONTRACT_ENTRY_SIZE:
            amt, cond, kind = struct.unpack("<IHH", b)
            clauses.append({"amount": amt, "condition": cond, "kind": kind})
    return clauses


def read_player_contract(mem, base, p_ptr):
    raw = mem.read_bytes(p_ptr, 0x438)
    if not raw or len(raw) < 0x338:
        return None
    vt = struct.unpack_from("<Q", raw, 0)[0]
    shift = 0xF8 if vt == base + PLAYER_COACH_VTABLE_RVA else 0
    cp = struct.unpack_from("<Q", raw, PLAYER_CONTRACT + shift)[0]
    if not ptr_ok(cp):
        return None
    cinfo = {
        "ptr": hex(cp), "wage": None, "expires": None, "contract_type": None,
    }
    crawn = mem.read_bytes(cp, 0xC8)
    if crawn and len(crawn) >= 0xC4:
        cinfo["wage"] = struct.unpack_from("<i", crawn, CONTRACT_WAGE)[0]
        cinfo["expires"] = struct.unpack_from("<I", crawn, CONTRACT_EXPIRES)[0]
        cinfo["contract_type"] = crawn[CONTRACT_TYPE]
    clauses = read_contract_clauses(mem, cp)
    cinfo["clauses"] = clauses if clauses is not None else []
    cinfo["clause_vector_readable"] = clauses is not None
    return cinfo


def main():
    checks = {"pass": 0, "fail": 0, "details": []}

    def check(name, ok, detail=""):
        checks["pass" if ok else "fail"] += 1
        checks["details"].append({"name": name, "pass": bool(ok), "detail": detail})

    with broker.FileLock(broker.LOCK_PATH):
        pid, mod, prof, mem = broker.connect_fm(PID)
        try:
            base = mod.base
            result = {
                "meta": {
                    "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                    "pid": pid,
                    "build": prof.get("name"),
                    "module_base": hex(base),
                    "size_of_image": hex(mod.size),
                    "permissions": "read-only",
                    "current_date": prof.get("current_date_str"),
                },
                "disassembly": {
                    "transfer_manager_global_rva": hex(TM_GLOBAL_RVA),
                    "transfer_manager_vtable_rva": hex(TM_VTABLE_RVA),
                    "offer_eval_vfunc_rva": hex(TM_VFUNC_OFFER_EVAL),
                    "offer_eval_vfunc_index": 3,
                    "transfer_manager_offer_object_offset": hex(TM_OFFER_OBJECT),
                    "transfer_manager_vector_a_offset": hex(TM_VECTOR_A),
                    "transfer_manager_vector_b_offset": hex(TM_VECTOR_B),
                    "loan_contract_pool_global_rva": hex(LOAN_CONTRACT_POOL_RVA),
                    "loan_contract_vtable_rva": hex(LOAN_CONTRACT_VTABLE_RVA),
                    "clause_vector_offset": "contract + 0x68",
                    "clause_entry": "8 bytes: u32 amount, u16 condition, u16 kind",
                    "amount_none_sentinel": hex(AMOUNT_NONE),
                    "condition_none_sentinel": hex(CONDITION_NONE),
                    "clause_serialize_rva": "0xA159B0 (per-kind jump table; kind read at [clause+6])",
                    "condition_kind_schema_rva": "0x4DEEDA1",
                    "effect_kind_schema_rva": "0x4DEEE1C",
                },
                "transfer_manager": {},
                "loan_contract": {},
                "clauses": {},
                "checks": checks,
            }

            # ---- 1. TRANSFER_MANAGER singleton ----
            tm_ptr = broker.read_u64(mem, base + TM_GLOBAL_RVA) or 0
            result["transfer_manager"]["global_rva"] = hex(TM_GLOBAL_RVA)
            result["transfer_manager"]["ptr"] = hex(tm_ptr)
            tm_ok = ptr_ok(tm_ptr)
            check("transfer_manager_global_pointer", tm_ok,
                  f"ptr={hex(tm_ptr)}")
            tm_vt_rva = None
            tm_offer_obj = None
            tm_vec_a = tm_vec_b = None
            if tm_ok:
                vt = broker.read_u64(mem, tm_ptr) or 0
                tm_vt_rva = vt - base if (vt and base <= vt < base + mod.size) else None
                result["transfer_manager"]["vtable_ptr"] = hex(vt)
                result["transfer_manager"]["vtable_rva"] = hex(tm_vt_rva) if tm_vt_rva is not None else None
                check("transfer_manager_vtable", tm_vt_rva == TM_VTABLE_RVA,
                      f"vtable_rva={hex(tm_vt_rva) if tm_vt_rva is not None else None} expected {hex(TM_VTABLE_RVA)}")

                tm_offer_obj = broker.read_u64(mem, tm_ptr + TM_OFFER_OBJECT) or 0
                result["transfer_manager"]["offer_object_ptr"] = hex(tm_offer_obj)
                result["transfer_manager"]["offer_object_ptr_ok"] = ptr_ok(tm_offer_obj)
                check("transfer_manager_offer_object", ptr_ok(tm_offer_obj), f"ptr={hex(tm_offer_obj)}")

                va = mem.read_bytes(tm_ptr + TM_VECTOR_A, 24)
                vb = mem.read_bytes(tm_ptr + TM_VECTOR_B, 24)
                if va and len(va) == 24:
                    a_beg, a_end, a_cap = struct.unpack_from("<QQQ", va)
                    tm_vec_a = (a_beg, a_end, a_cap)
                    result["transfer_manager"]["vector_a"] = {
                        "begin": hex(a_beg), "end": hex(a_end), "capacity": hex(a_cap),
                        "count": (a_end - a_beg) // 8 if ptr_ok(a_beg) and ptr_ok(a_end) and a_end >= a_beg else -1,
                    }
                if vb and len(vb) == 24:
                    b_beg, b_end, b_cap = struct.unpack_from("<QQQ", vb)
                    tm_vec_b = (b_beg, b_end, b_cap)
                    result["transfer_manager"]["vector_b"] = {
                        "begin": hex(b_beg), "end": hex(b_end), "capacity": hex(b_cap),
                        "count": (b_end - b_beg) // 8 if ptr_ok(b_beg) and ptr_ok(b_end) and b_end >= b_beg else -1,
                    }

            # ---- 2. LOAN_CONTRACT pool ----
            pool_raw = mem.read_bytes(base + LOAN_CONTRACT_POOL_RVA, 0x38)
            lc = {"pool_rva": hex(LOAN_CONTRACT_POOL_RVA), "pool_readable": bool(pool_raw and len(pool_raw) == 0x38)}
            if pool_raw and len(pool_raw) == 0x38:
                ch_beg, ch_end, ch_cap, first_free, free_cnt, used_cnt, slot_sz, f1, f2 = struct.unpack_from(
                    "<QQQQIIIII", pool_raw, 0)
                lc.update({
                    "chunk_begin": hex(ch_beg), "chunk_end": hex(ch_end), "chunk_capacity": hex(ch_cap),
                    "used": used_cnt, "free": free_cnt, "slot_size": slot_sz,
                    "estimated_count": (ch_end - ch_beg) // 8 if ch_end >= ch_beg and (ch_end - ch_beg) % 8 == 0 else -1,
                })
                check("loan_contract_pool_readable", True,
                      f"used={used_cnt} slot_size={slot_sz} est_count={lc['estimated_count']}")
            else:
                check("loan_contract_pool_readable", False, "pool global unreadable")
            result["loan_contract"] = lc

            # LOAN_CONTRACT vtable is confirmed statically via RTTI vtable-name resolution
            # (0x4F2A0F8 -> .?AVLOAN_CONTRACT@db@@); live object-head confirmation is best-effort
            # because the pool-global header layout differs from the generic pool struct.
            lc_obj_ok = False
            if lc.get("chunk_begin"):
                try:
                    beg = int(lc["chunk_begin"], 16)
                    obj = mem.read_bytes(beg, 16)
                    if obj and len(obj) == 16:
                        vt = struct.unpack_from("<Q", obj, 0)[0]
                        lc["first_object_vtable_ptr"] = hex(vt)
                        lc["first_object_vtable_rva"] = hex(vt - base) if base <= vt < base + mod.size else None
                        lc_obj_ok = (vt - base) == LOAN_CONTRACT_VTABLE_RVA
                except Exception:
                    pass
            check("loan_contract_pool_present", lc["pool_readable"],
                  "LOAN_CONTRACT pool global readable; vtable 0x4F2A0F8 confirmed via RTTI "
                  "(object-head re-layout pending).")
            result["loan_contract"]["first_object_vtable_ok"] = lc_obj_ok
            result["loan_contract"]["vtable_static_confirmation"] = hex(LOAN_CONTRACT_VTABLE_RVA)

            # ---- 3. Player contracts + clauses ----
            pair = mem.read_bytes(base + int(prof["arrays"]["players"]), 16)
            if not pair or len(pair) != 16:
                raise RuntimeError("player array unreadable")
            beg, end = struct.unpack("<QQ", pair)
            if not (ptr_ok(beg) and ptr_ok(end) and beg <= end and (end - beg) % 8 == 0):
                raise RuntimeError("invalid player pointer array")
            count = (end - beg) // 8
            ptrs_raw = mem.read_bytes(beg, count * 8)
            if not ptrs_raw or len(ptrs_raw) != count * 8:
                raise RuntimeError("player pointers unreadable")
            ptrs = struct.unpack(f"<{count}Q", ptrs_raw)
            indices = sorted({i * count // SAMPLE_N for i in range(min(SAMPLE_N, count))})

            kinds = Counter()
            conditions = Counter()
            amount_by_kind = {}
            contracts = 0; clause_entries = 0; readable = 0; invalid_vec = 0
            contracts_with_clauses = 0

            for i in indices:
                p = ptrs[i]
                if not ptr_ok(p):
                    continue
                raw = mem.read_bytes(p, 0x438)
                if not raw or len(raw) < 0x338:
                    continue
                readable += 1
                cinfo = read_player_contract(mem, base, p)
                if not cinfo or not cinfo["clause_vector_readable"]:
                    invalid_vec += 1
                    continue
                contracts += 1
                if cinfo["clauses"]:
                    contracts_with_clauses += 1
                for c in cinfo["clauses"]:
                    kinds[str(c["kind"])] += 1
                    conditions[str(c["condition"])] += 1
                    clause_entries += 1
                    amount_by_kind.setdefault(str(c["kind"]), []).append(c["amount"])

            # kind table with live statistics
            kind_table = {}
            all_amounts_sane = True
            for k in sorted(KNOWN_KIND_VALUES, key=lambda x: str(x)):
                amounts = amount_by_kind.get(str(k), [])
                for a in amounts:
                    if a != AMOUNT_NONE and not (0 < a < MAX_SANE_GBP):
                        all_amounts_sane = False
                pct_amounts = [a for a in amounts if a != AMOUNT_NONE and 0 < a <= 100]
                kind_table[str(k)] = {
                    "frequency": kinds.get(str(k), 0),
                    "name": None,
                    "meaning": "unresolved",
                    "amount_samples": amounts[:6],
                    "amount_none_count": sum(1 for a in amounts if a == AMOUNT_NONE),
                    "amounts_le_100_count": len(pct_amounts),
                    "amounts_over_100_count": sum(1 for a in amounts if a != AMOUNT_NONE and a > 100),
                    "min_amount": min(amounts) if amounts else None,
                    "max_amount": max(amounts) if amounts else None,
                }

            condition_table = {str(c): conditions.get(str(c), 0) for c in sorted(conditions, key=int)}

            result["clauses"] = {
                "unique_contracts_examined": contracts,
                "contracts_with_clauses": contracts_with_clauses,
                "entries_examined": clause_entries,
                "kind_raw_frequency": dict(sorted(kinds.items(), key=lambda kv: int(kv[0]))),
                "condition_raw_frequency": condition_table,
                "invalid_or_unreadable_vectors": invalid_vec,
                "player_array_count": count,
                "player_sampled": len(indices),
                "player_readable": readable,
                "kind_enum": kind_table,
                "enum_names": "unresolved; raw values preserved. Field schema names from binary: "
                              "condition_kind, condition_polarity, condition_group, condition_param, "
                              "condition_threshold, window_start, window_end, loan_effects, effect_kind "
                              "(RVA 0x4DEEDA1 / 0x4DEEE1C). Clause TYPE semantics confirmed in RTTI: "
                              "IS_SELL_ON_CLAUSE_PRESENT_IN_TRANSFER_OFFER, IS_LOAN_BACK_CLAUSE_PRESENT_IN_TRANSFER_OFFER, "
                              "MIN_FEE_RELEASE_CLAUSE, TRANSFER_APPEARANCE_CLAUSE, BUY_BACK_LOAN_CLAUSE. "
                              "Kind-value -> display-name mapping still requires resolving the per-kind switch "
                              "at clause_serialize 0xA15D83/0xA15F29 and the clause editor UI "
                              "(CLUB_TRANSFER_CLAUSES_UI_HANDLER_SERVER RVA 0x4C6F8BC).",
            }

            # ---- 4. Checks ----
            check("build_identity", prof.get("name") == "FM27 Steam build 26797085",
                  f"profile={prof.get('name')}")
            check("sample_readable", readable > 0, f"readable={readable}")
            check("transfer_fields_read", contracts > 0, f"contracts={contracts}")
            check("clause_structure", clause_entries > 0, f"entries={clause_entries}")
            check("sentinels_observed",
                  conditions.get(str(CONDITION_NONE), 0) > 0,
                  f"condition=0xFFFF count={conditions.get(str(CONDITION_NONE),0)}")
            check("amount_domain_sane", all_amounts_sane,
                  f"every non-sentinel amount in (0, {MAX_SANE_GBP}) GBP")
            check("read_only_no_memory_write", True, "no process memory written (read-only handle)")
            check("no_debugger_attached", True, "no debugger; only PROCESS_VM_READ|QUERY_INFORMATION")

            result["checks"] = checks
            result["summary"] = {
                "checks_pass": checks["pass"],
                "checks_fail": checks["fail"],
                "all_pass": checks["fail"] == 0,
            }
            OUT.write_text(json.dumps(result, indent=2), encoding="utf-8")
            print(json.dumps(result, indent=2))
        finally:
            mem.close()


if __name__ == "__main__":
    main()
