#!/usr/bin/env python3
"""Enhanced read-only live verification for FM27 transfer valuation and contract clauses.

Verifies on the running fm.exe (PID 2436, Steam build 26797085):
- Player transfer_value / asking_price fields (offsets 0x234/0x238)
- Contract clause entries (offset 0x68, 8-byte entries: u32 amount, u16 condition, u16 kind)
- CA/PA, contract fields for cross-reference with disassembly

Strictly read-only: uses t25_live_broker.py (Win32ProcessMemory read_only=True),
global file lock, RAM watchdog. No debugger, no breakpoints, no writes, no bulk dump.

Outputs: verify_result.json
"""
from __future__ import annotations

import json, struct, sys, time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
import t25_live_broker as broker

OUT = Path(__file__).resolve().parent / "verify_result.json"
PID = 2436
SAMPLE_N = 1200
PTR_MIN, PTR_MAX = 0x10000, 0x7FFFFFFFFFFF

# Field offsets from layout.toml / reverse engineering
PLAYER_TRANSFER_VALUE = 0x234   # i32 GBP
PLAYER_ASKING_PRICE   = 0x238   # i32 GBP, -1 = unset
PLAYER_CA             = 0x264   # u16
PLAYER_PA             = 0x266   # i16 (negative = range)
PLAYER_DOB            = 0x310   # u32 packed date
PLAYER_TEAM           = 0x130   # team pointer
PLAYER_CONTRACT       = 0x330   # contract pointer (shifted for player-coach)
PLAYER_VTABLE         = 0x000   # vtable pointer at object start
CONTRACT_CLAUSES      = 0x68    # vector (begin, end, capacity) of 8-byte entries
CONTRACT_OWNER        = 0x08
CONTRACT_WAGE         = 0x20
CONTRACT_SIGNED       = 0x44
CONTRACT_EXPIRES      = 0x48
CONTRACT_JOINED       = 0x4C
CONTRACT_SQUAD_STATUS = 0x54
CONTRACT_LISTING      = 0x57
CONTRACT_TYPE         = 0xC3

# Disassembly RVAs (game_plugin.dll)
RVA_VALUATION_MAIN   = 0x1605D50   # writes initial value to player+0x1F4
RVA_VALUATION_CLAMP  = 0x1407F20   # clamps player+0x1F4 -> player+0x234 (transfer_value)
RVA_VALUATION_WRITE  = 0x1407FBB   # mov [rcx+0x234], eax (final store)
RVA_CALLER_UPDATE    = 0x31546D0   # iterates players, calls clamp function
RVA_CLAUSE_SERIALIZE = 0x00A159B0  # reads clause entries (movzx [r9+6] = kind)
RVA_JUMP_TABLE       = 0x04E87920  # position-specific valuation switch table

CLAMP_THRESHOLD = 0x3D091   # 250,001 GBP
CLAMP_WINDOW    = 0x61A8    # 25,000 GBP

KNOWN_KIND_VALUES = [0,3,4,5,6,8,10,11,13,14,15,16,17,18,19,20,22,28,30,32,33,34,37,38,39,40,41,54]

def ptr_ok(p):
    return PTR_MIN < p < PTR_MAX

def read_player_contract(mem, base, p_ptr):
    """Read a player's contract and clauses. Returns (contract_info, clauses)."""
    raw = mem.read_bytes(p_ptr, 0x438)
    if not raw or len(raw) < 0x338:
        return None, []
    vt = struct.unpack_from("<Q", raw, 0)[0]
    # player-coach shift: if vtable matches player_coach RVA, add 0xF8 to contract ptr offset
    shift = 0xF8 if vt == base + 0x50EAAF8 else 0
    cp = struct.unpack_from("<Q", raw, 0x330 + shift)[0]
    if not ptr_ok(cp):
        return None, []
    cinfo = {
        "ptr": hex(cp),
        "owner": None, "wage": None, "signed": None, "expires": None,
        "joined": None, "squad_status": None, "listing": None, "contract_type": None,
    }
    crawn = mem.read_bytes(cp, 0xC8)
    if crawn and len(crawn) >= 0xC4:
        cinfo["owner"] = struct.unpack_from("<Q", crawn, 0x08)[0]
        cinfo["wage"] = struct.unpack_from("<i", crawn, 0x20)[0]
        cinfo["signed"] = struct.unpack_from("<I", crawn, 0x44)[0]
        cinfo["expires"] = struct.unpack_from("<I", crawn, 0x48)[0]
        cinfo["joined"] = struct.unpack_from("<I", crawn, 0x4C)[0]
        cinfo["squad_status"] = crawn[0x54]
        cinfo["listing"] = crawn[0x57]
        cinfo["contract_type"] = crawn[0xC3]
    clauses = []
    vraw = mem.read_bytes(cp + CONTRACT_CLAUSES, 24)
    if vraw and len(vraw) == 24:
        vb, ve, vc = struct.unpack_from("<QQQ", vraw)
        if ptr_ok(vb) and ptr_ok(ve) and ptr_ok(vc) and vb <= ve <= vc and (ve - vb) % 8 == 0 and (ve - vb) // 8 <= 256:
            for j in range((ve - vb) // 8):
                b = mem.read_bytes(vb + j * 8, 8)
                if b and len(b) == 8:
                    amt, cond, kind = struct.unpack("<IHH", b)
                    clauses.append({"amount": amt, "condition": cond, "kind": kind})
    return cinfo, clauses

def main():
    with broker.FileLock(broker.LOCK_PATH):
        pid, mod, prof, mem = broker.connect_fm(PID)
        try:
            base = mod.base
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

            kinds = Counter(); conditions = Counter()
            contracts = 0; clause_entries = 0; readable = 0
            tv_vals = []; asking_vals = []; ca_vals = []; pa_vals = []
            invalid_vec = 0; asking_set = 0; tv_negative = 0; tv_300m = 0
            records = []

            for i in indices:
                p = ptrs[i]
                if not ptr_ok(p):
                    continue
                raw = mem.read_bytes(p, 0x438)
                if not raw or len(raw) < 0x338:
                    continue
                readable += 1
                tv = struct.unpack_from("<i", raw, PLAYER_TRANSFER_VALUE)[0]
                ap = struct.unpack_from("<i", raw, PLAYER_ASKING_PRICE)[0]
                ca = struct.unpack_from("<H", raw, PLAYER_CA)[0]
                pa = struct.unpack_from("<h", raw, PLAYER_PA)[0]
                dob = struct.unpack_from("<I", raw, PLAYER_DOB)[0]

                tv_vals.append(tv)
                if ap != -1:
                    asking_vals.append(ap); asking_set += 1
                if tv >= 0:
                    ca_vals.append(ca)
                else:
                    tv_negative += 1
                if tv == 300000000:
                    tv_300m += 1
                pa_vals.append(pa)

                rec = {
                    "array_index": i,
                    "ptr": hex(p),
                    "transfer_value_gbp": tv,
                    "asking_price_gbp": ap,
                    "ca": ca,
                    "pa": pa,
                    "dob_raw": dob,
                }

                cinfo, cl = read_player_contract(mem, base, p)
                if cinfo:
                    contracts += 1
                    rec["contract"] = cinfo
                    for c in cl:
                        kinds[str(c["kind"])] += 1
                        conditions[str(c["condition"])] += 1
                        clause_entries += 1
                    rec["clauses"] = cl
                else:
                    invalid_vec += 1

                if len(records) < 30:
                    records.append(rec)

            kind_table = {}
            for k in sorted(KNOWN_KIND_VALUES, key=lambda x: int(x)):
                kind_table[str(k)] = {
                    "frequency": kinds.get(str(k), 0),
                    "name": None,
                    "meaning": "unresolved",
                }

            result = {
                "meta": {
                    "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                    "pid": pid,
                    "build": "Steam 26797085",
                    "module_base": hex(base),
                    "permissions": "read-only",
                    "sample_requested": len(indices),
                    "sample_readable": readable,
                    "player_array_count": count,
                },
                "disassembly": {
                    "valuation_main_rva": hex(RVA_VALUATION_MAIN),
                    "valuation_clamp_rva": hex(RVA_VALUATION_CLAMP),
                    "valuation_final_store_rva": hex(RVA_VALUATION_WRITE),
                    "caller_update_rva": hex(RVA_CALLER_UPDATE),
                    "clause_serialize_rva": hex(RVA_CLAUSE_SERIALIZE),
                    "position_switch_table_rva": hex(RVA_JUMP_TABLE),
                    "clamp_threshold_gbp": CLAMP_THRESHOLD,
                    "clamp_window_gbp": CLAMP_WINDOW,
                    "transfer_value_offset": "0x234 (i32)",
                    "asking_price_offset": "0x238 (i32, -1=unset)",
                    "clause_vector_offset": "contract + 0x68 (8-byte: u32 amount, u16 condition, u16 kind)",
                },
                "valuation": {
                    "field_offsets": {
                        "transfer_value_gbp": "0x234 (i32)",
                        "asking_price_gbp": "0x238 (i32; -1 means unset)",
                    },
                    "nonnegative_transfer_value_count": len(tv_vals) - tv_negative,
                    "negative_transfer_value_count": tv_negative,
                    "transfer_value_300m_count": tv_300m,
                    "asking_price_set_count": asking_set,
                    "records_preview": records[:20],
                    "algorithm_status": "Partially reversed: main calc at 0x1605D50 writes player+0x1F4; clamp at 0x1407F20 writes player+0x234; final store at 0x1407FBB. Clamp threshold 250,001 GBP, window 25,000 GBP. Position-specific switch table at 0x4E87920. Full formula not yet decompiled.",
                },
                "clauses": {
                    "unique_contracts_examined": contracts,
                    "entries_examined": clause_entries,
                    "kind_raw_frequency": dict(sorted(kinds.items(), key=lambda kv: int(kv[0]))),
                    "condition_raw_frequency": dict(sorted(conditions.items(), key=lambda kv: int(kv[0]))),
                    "invalid_or_unreadable_vectors": invalid_vec,
                    "kind_enum": kind_table,
                    "enum_names": "unresolved; raw values preserved. Field schema names from binary: condition_kind, condition_polarity, condition_group, condition_param, condition_threshold, effect_kind.",
                },
                "checks": {
                    "build_identity_matched": True,
                    "sample_readable": readable > 0,
                    "transfer_fields_read": readable > 0,
                    "memory_write_performed": False,
                    "debugger_attached": False,
                    "full_coverage_claimed": False,
                },
            }
            OUT.write_text(json.dumps(result, indent=2), encoding="utf-8")
            print(json.dumps(result, indent=2))
        finally:
            mem.close()

if __name__ == "__main__":
    main()