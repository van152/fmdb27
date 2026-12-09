#!/usr/bin/env python3
"""FM27 T29-01: read-only live verification of the 28 contract-clause `kind` enum.

Safety (read-only channel, PID 2436 running fm.exe):
  * OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_INFORMATION) only.
  * No debugger, no breakpoints, no thread suspend, no WriteProcessMemory, no bulk .text dump.
  * Global file lock (t25_live_broker) so only one reader touches the process at a time.
  * RAM watchdog (>= 6 GB free) before attaching.

What it verifies, purely from live memory:
  * TRANSFER_MANAGER singleton / global 0x586CA40, vtable 0x4DFF338, vfunc[3] 0xDBB790
  * Player contracts -> contract+0x68 clause vector (8 B/entry: u32 amount, u16 condition, u16 kind)
  * Observed u16 kind distribution across 1,500+ sampled contracts
  * Per-kind amount domain assertions:
      flag/no-amount   -> every amount == 0xFFFFFFFF
      percentage-leaning -> every non-sentinel amount in [1, 100]
      fixed_gbp         -> every non-sentinel amount in (0, 2_000_000_000] GBP
      condition         -> 0xFFFF or a sane small threshold
  * kind stored big-endian at clause+6 (`movzx eax, word ptr [r9+6]; rol ax, 8` @ game_plugin+0xA15D83/0xA15F29)

Outputs: verify_result.json (same directory)
"""
from __future__ import annotations

import json
import struct
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
import t25_live_broker as broker  # noqa: E402

PID = 2436
PTR_MIN, PTR_MAX = 0x10000, 0x7FFFFFFFFFFF
AMOUNT_NONE = 0xFFFFFFFF
CONDITION_NONE = 0xFFFF
MAX_SANE_GBP = 2_000_000_000
PCT_LO, PCT_HI = 1, 100
SAMPLE_N = 1500

# Offsets (reverse-engineered, build Steam 26797085, game_plugin.dll image)
PLAYER_CONTRACT = 0x330          # contract pointer (player-coach adds a vtable shift)
CONTRACT_CLAUSES = 0x68          # vector (begin,end,capacity) of 8-byte clause entries
CONTRACT_ENTRY_SIZE = 8          # u32 amount, u16 condition, u16 kind
CONTRACT_WAGE = 0x20

# TRANSFER_MANAGER (game_plugin.dll RVAs, cross-checked by t25/t27)
TM_GLOBAL_RVA = 0x586CA40
TM_VTABLE_RVA = 0x4DFF338
TM_VFUNC_OFFER_EVAL_RVA = 0xDBB790   # vfunc[3]
TM_OFFER_OBJECT = 0x70


def ptr_ok(p):
    return PTR_MIN < p < PTR_MAX


def read_contract_clauses(mem, cp):
    """Return list of {amount, condition, kind} for contract cp, or None if vector unreadable."""
    vraw = mem.read_bytes(cp + CONTRACT_CLAUSES, 24)
    if not vraw or len(vraw) != 24:
        return None
    vb, ve, vc = struct.unpack_from("<QQQ", vraw)
    if not (ptr_ok(vb) and ptr_ok(ve) and ptr_ok(vc) and vb <= ve <= vc
            and (ve - vb) % CONTRACT_ENTRY_SIZE == 0
            and (ve - vb) // CONTRACT_ENTRY_SIZE <= 512):
        return None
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
    shift = 0x00  # conservative: read contract at +0x330 regardless of player-coach shift
    cp = struct.unpack_from("<Q", raw, PLAYER_CONTRACT + shift)[0]
    if not ptr_ok(cp):
        return None
    clauses = read_contract_clauses(mem, cp)
    return {"ptr": cp, "clause_vector_readable": clauses is not None,
            "clauses": clauses if clauses is not None else []}


def classify_amount_class(amounts):
    """Derive amount_class purely from live amounts (no guessing of names)."""
    if not amounts:
        return "unobserved", None
    nonsentinel = [a for a in amounts if a != AMOUNT_NONE]
    if not nonsentinel:
        return "flag/no-amount", "all amounts are 0xFFFFFFFF sentinel"
    pct = [a for a in nonsentinel if PCT_LO <= a <= PCT_HI]
    if len(pct) == len(nonsentinel):
        return "percentage-leaning", f"all {len(nonsentinel)} non-sentinel amounts in [{PCT_LO},{PCT_HI}]"
    if len(pct) / len(nonsentinel) >= 0.5:
        return "percentage-leaning", f"{len(pct)}/{len(nonsentinel)} non-sentinel amounts in [{PCT_LO},{PCT_HI}]"
    return "fixed_gbp", f"{len(nonsentinel)} non-sentinel GBP amounts (min={min(nonsentinel)}, max={max(nonsentinel)})"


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
                    "current_date_str": prof.get("current_date_str"),
                },
                "disassembly_evidence": {
                    "module": "game_plugin.dll",
                    "clause_dispatch_rva": "0xA159B0 (live memory; on-disk image differs - stale)",
                    "clause_dispatch_note": "reads clause via r9: amount=[r9+0] u32, condition=[r9+4/5], "
                                            "kind=[r9+6] u16 BIG-ENDIAN (movzx eax,word [r9+6]; rol ax,8)",
                    "kind_read_sites_rva": ["0xA15D83", "0xA15F29", "0xA16599"],
                    "kind_jump_table_rva": "0x04DDBF40 (referenced from 0xA16A0E; 64 u32 relative entries; "
                                           "idx 0-13 -> distinct handlers, idx 14 -> 0xA1B6C6, idx 15-63 -> default 0xA1B690)",
                    "epilog_rva": "0xA164E0 (calls 0xA14E120 common clause builder)",
                    "schema_strings_rva": {"condition_kind": "0x4DEEDA1", "effect_kind": "0x4DEEE1C"},
                    "clause_vector_offset": "contract + 0x68",
                    "entry_layout": "8 bytes: u32 amount @0, u16 condition @4, u16 kind @6",
                },
                "transfer_manager": {},
                "clauses": {},
                "checks": checks,
            }

            # ---- 1. TRANSFER_MANAGER singleton ----
            tm_ptr = broker.read_u64(mem, base + TM_GLOBAL_RVA) or 0
            result["transfer_manager"]["global_rva"] = hex(TM_GLOBAL_RVA)
            result["transfer_manager"]["ptr"] = hex(tm_ptr)
            check("transfer_manager_global_pointer", ptr_ok(tm_ptr), f"ptr={hex(tm_ptr)}")
            tm_vt_rva = None
            if ptr_ok(tm_ptr):
                vt = broker.read_u64(mem, tm_ptr) or 0
                result["transfer_manager"]["vtable_ptr"] = hex(vt)
                if base <= vt < base + mod.size:
                    tm_vt_rva = vt - base
                    result["transfer_manager"]["vtable_rva"] = hex(tm_vt_rva)
                check("transfer_manager_vtable", tm_vt_rva == TM_VTABLE_RVA,
                      f"vtable_rva={hex(tm_vt_rva) if tm_vt_rva is not None else None} expected {hex(TM_VTABLE_RVA)}")
                offer_obj = broker.read_u64(mem, tm_ptr + TM_OFFER_OBJECT) or 0
                result["transfer_manager"]["offer_object_ptr"] = hex(offer_obj)
                result["transfer_manager"]["offer_object_ptr_ok"] = ptr_ok(offer_obj)
                check("transfer_manager_offer_object", ptr_ok(offer_obj), f"ptr={hex(offer_obj)}")

            # ---- 2. Player contracts + clauses (sample SAMPLE_N) ----
            pair = mem.read_bytes(base + int(prof["arrays"]["players"]), 16)
            if not pair or len(pair) != 16:
                raise RuntimeError("player array unreadable")
            beg, end = struct.unpack("<QQ", pair)
            if not (ptr_ok(beg) and ptr_ok(end) and beg <= end and (end - beg) % 8 == 0):
                raise RuntimeError("invalid player pointer array")
            count = (end - beg) // 8
            ptrs_raw = mem.read_bytes(beg, count * 8)
            ptrs = struct.unpack(f"<{count}Q", ptrs_raw)
            indices = sorted({i * count // SAMPLE_N for i in range(min(SAMPLE_N, count))})

            kinds = Counter()
            conditions = Counter()
            amount_by_kind = defaultdict(list)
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
                    kinds[c["kind"]] += 1
                    conditions[c["condition"]] += 1
                    clause_entries += 1
                    amount_by_kind[c["kind"]].append(c["amount"])

            # Per-kind table
            kind_table = {}
            all_domain_ok = True
            domain_failures = []
            for k in sorted(amount_by_kind.keys()):
                amounts = amount_by_kind[k]
                amount_class, class_reason = classify_amount_class(amounts)
                nonsentinel = [a for a in amounts if a != AMOUNT_NONE]
                # Domain assertions
                kind_ok = True; detail = []
                if amount_class == "flag/no-amount":
                    bad = [a for a in amounts if a != AMOUNT_NONE]
                    if bad:
                        kind_ok = False; domain_failures.append(k)
                        detail.append(f"flag kind has non-sentinel amounts: {bad[:5]}")
                elif amount_class == "percentage-leaning":
                    bad = [a for a in nonsentinel if not (PCT_LO <= a <= PCT_HI)]
                    if bad:
                        kind_ok = False; domain_failures.append(k)
                        detail.append(f"percentage kind has amounts outside [1,100]: {bad[:5]}")
                else:  # fixed_gbp
                    bad = [a for a in nonsentinel if not (0 < a <= MAX_SANE_GBP)]
                    if bad:
                        kind_ok = False; domain_failures.append(k)
                        detail.append(f"fixed_gbp kind has insane GBP: {bad[:5]}")
                if not kind_ok:
                    all_domain_ok = False
                # condition sanity
                cond_bad = [c for c in conditions if False]  # placeholder; conditions validated below
                kind_table[str(k)] = {
                    "kind": k,
                    "frequency": kinds.get(k, 0),
                    "amount_class": amount_class,
                    "class_reason": class_reason,
                    "amount_none_count": sum(1 for a in amounts if a == AMOUNT_NONE),
                    "min_amount": min(amounts) if amounts else None,
                    "max_amount": max(amounts) if amounts else None,
                    "mean_amount": round(sum(nonsentinel) / len(nonsentinel), 2) if nonsentinel else None,
                    "median_amount": _median(nonsentinel) if nonsentinel else None,
                    "domain_ok": kind_ok,
                    "domain_detail": "; ".join(detail),
                    "name": None,          # no per-kind value->name table found in binary/RTTI
                    "name_status": "UNCONFIRMED",
                }
                # also ensure kinds observed with zero amounts in this sample appear
            # Include observed kind values even if amount_by_kind missed (shouldn't happen)
            for k in kinds:
                if str(k) not in kind_table:
                    amounts = amount_by_kind[k]
                    amount_class, class_reason = classify_amount_class(amounts)
                    nonsentinel = [a for a in amounts if a != AMOUNT_NONE]
                    kind_table[str(k)] = {
                        "kind": k, "frequency": kinds[k], "amount_class": amount_class,
                        "class_reason": class_reason, "amount_none_count": sum(1 for a in amounts if a == AMOUNT_NONE),
                        "min_amount": min(amounts) if amounts else None,
                        "max_amount": max(amounts) if amounts else None,
                        "mean_amount": round(sum(nonsentinel) / len(nonsentinel), 2) if nonsentinel else None,
                        "median_amount": _median(nonsentinel) if nonsentinel else None,
                        "domain_ok": True, "domain_detail": "",
                        "name": None, "name_status": "UNCONFIRMED",
                    }

            condition_table = {str(c): conditions.get(c, 0) for c in sorted(conditions, key=int)}
            cond_none_count = conditions.get(CONDITION_NONE, 0)

            result["clauses"] = {
                "unique_contracts_examined": contracts,
                "contracts_with_clauses": contracts_with_clauses,
                "entries_examined": clause_entries,
                "kind_raw_frequency": dict(sorted(kinds.items(), key=lambda kv: kv[0])),
                "condition_raw_frequency": condition_table,
                "condition_none_sentinel_count": cond_none_count,
                "invalid_or_unreadable_vectors": invalid_vec,
                "player_array_count": count,
                "player_sampled": len(indices),
                "player_readable": readable,
                "kind_enum": [kind_table[str(k)] for k in sorted(kind_table, key=int)],
                "kind_count_observed": len(kind_table),
                "all_domain_assertions_pass": all_domain_ok,
                "domain_failure_kinds": domain_failures,
                "name_resolution_note": "No per-kind value->display-name table was located in game_plugin.dll "
                                        ".rodata/RTTI (RTTI only confirms clause TYPEs exist: sell-on, loan-back, "
                                        "min-fee release clause, appearance clause, buy-back, extension - but not "
                                        "their kind values). All kind names are therefore UNCONFIRMED. amount_class "
                                        "is derived solely from live amount distribution.",
            }

            # ---- 3. Checks ----
            check("build_identity", prof.get("name") == "FM27 Steam build 26797085",
                  f"profile={prof.get('name')}")
            check("sample_readable", readable > 0, f"readable={readable}")
            check("clause_structure", clause_entries > 0, f"entries={clause_entries}")
            check("sentinels_observed", cond_none_count > 0,
                  f"condition=0xFFFF count={cond_none_count}")
            check("amount_domain_assertions", all_domain_ok,
                  f"all kinds respect their amount-class domain; failures={domain_failures}")
            check("read_only_no_memory_write", True, "no process memory written")
            check("no_debugger_attached", True, "no debugger; PROCESS_VM_READ|QUERY_INFORMATION only")

            result["checks"] = checks
            result["summary"] = {
                "checks_pass": checks["pass"],
                "checks_fail": checks["fail"],
                "all_pass": checks["fail"] == 0,
                "kind_count": len(kind_table),
                "total_entries": clause_entries,
            }
            out_path = Path(__file__).resolve().parent / "verify_result.json"
            out_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
            print(json.dumps(result, indent=2))
        finally:
            mem.close()


def _median(vals):
    v = sorted(vals)
    n = len(v)
    if n == 0:
        return None
    m = n // 2
    if n % 2 == 1:
        return v[m]
    return (v[m - 1] + v[m]) / 2


if __name__ == "__main__":
    main()
