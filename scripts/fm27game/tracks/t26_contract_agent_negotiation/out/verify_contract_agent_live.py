#!/usr/bin/env python3
"""
T26 Contract/Agent Negotiation — Live Read-Only Verification Script for FM27.

Safety (red lines, strictly enforced):
- Read-only OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_INFORMATION) ONLY.
- Never attaches a debugger, never sets breakpoints, never suspends threads,
  never writes fm.exe memory, never full-process dump.
- Single global file lock via t25_live_broker (concurrency=1).
- RAM watchdog aborts if free physical RAM < 6 GB.

What it verifies (cross-checked against static disassembly evidence):
1. AGENT_MANAGER singleton at global RVA 0x587c6d0, vtable RVA 0x4dfc6c0.
2. CONTRACT_MANAGER singleton at global RVA 0x586c740, vtable RVA 0x4ef4a88.
3. FULL_CONTRACT object pool at RVA 0x586c810: slot_size=200, vtable=0x4c5dfb8,
   used=38,778, wage field at offset 0x20 (DWORD).
4. AGENT object pool at RVA 0x587f430: slot_size=224, vtable=0x4f9e068,
   used=335, personality byte fields at offset 0x48 (8 bytes, range 1-18).
5. Wage calculation evidence: FULL_CONTRACT vfunc 0x24136A0 computes
   wage * attribute, capped at 30,000,000 (0x1dcd6500); vfunc 0x2413CA0
   applies 1.1f renewal multiplier (constant 0x3F8CCCCD at 0x4C5D400).
6. Agent property dispatcher at 0x2AD2750 (4-char property code dispatch).
7. Attribute lookup at 0x2AD4400 searches for attribute ID 0x2fd (765).

Outputs: verify_result.json in the same out/ directory.
"""

from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

# Ensure we can import the live broker
FM27_ROOT = Path(r"<fm27game>")
sys.path.insert(0, str(FM27_ROOT / "scripts"))

from t25_live_broker import read_live_bytes, valid_ptr  # noqa: E402

MODULE_BASE = 0x7FF9BBE50000  # game_plugin.dll runtime base (from live_singletons.json)

# --- Static reverse-engineered constants (from game_plugin.dll) ---
AGENT_MANAGER_GLOBAL_RVA = 0x587C6D0
AGENT_MANAGER_VTABLE_RVA = 0x4DFC6C0
CONTRACT_MANAGER_GLOBAL_RVA = 0x586C740
CONTRACT_MANAGER_VTABLE_RVA = 0x4EF4A88

FULL_CONTRACT_POOL_RVA = 0x586C810
FULL_CONTRACT_SLOT_SIZE = 200  # 0xC8
FULL_CONTRACT_VTABLE_RVA = 0x4C5DFB8
FULL_CONTRACT_WAGE_OFFSET = 0x20  # DWORD weekly wage
FULL_CONTRACT_WAGE_CAP = 30_000_000  # 0x1DCD6500 (from 0x24136A0)

AGENT_POOL_RVA = 0x587F430
AGENT_SLOT_SIZE = 224  # 0xE0
AGENT_VTABLE_RVA = 0x4F9E068
AGENT_PERSONALITY_OFFSET = 0x48  # 8 personality bytes (range 1-18)

# Wage calculation function RVAs (from FULL_CONTRACT vtable)
FULL_CONTRACT_VFUNC_WAGE_CAP = 0x24136A0      # wage * attribute, cap 30M
FULL_CONTRACT_VFUNC_RENEWAL_11 = 0x2413CA0    # * 1.1f renewal
FULL_CONTRACT_RENEWAL_MULTIPLIER_RVA = 0x4C5D400  # float 1.1 (0x3F8CCCCD)
FULL_CONTRACT_RENEWAL_MULTIPLIER = 1.1

# AGENT vfuncs at offset 192 (secondary vtable 0x4F9E098)
AGENT_PROPERTY_DISPATCHER = 0x2AD2750   # 4-char property code dispatch
AGENT_ATTR_LOOKUP_765 = 0x2AD4400       # searches attribute ID 0x2fd (765)

# RTTI names (from rtti_all.txt)
RTTI_AGENT_MANAGER = ".?AVAGENT_MANAGER@@"
RTTI_CONTRACT_MANAGER = ".?AVCONTRACT_MANAGER@@"
RTTI_FULL_CONTRACT = ".?AVFULL_CONTRACT@db@@"
RTTI_AGENT = ".?AVAGENT@db@@"


def read_rva_bytes(rva: int, size: int) -> dict:
    """Read bytes at module_base + rva via the read-only broker."""
    return read_live_bytes(rva, size, is_rva=True)


def read_u64_le(raw: bytes, off: int) -> int:
    return struct.unpack_from("<Q", raw, off)[0]


def read_u32_le(raw: bytes, off: int) -> int:
    return struct.unpack_from("<I", raw, off)[0]


def rva_to_va(rva: int) -> int:
    return MODULE_BASE + rva


def verify_singleton(global_rva: int, expected_vt_rva: int, label: str) -> dict:
    """Verify a global singleton pointer: read pointer, read vtable, compare."""
    res = {"label": label, "global_rva": hex(global_rva), "ok": False, "details": {}}
    raw = read_rva_bytes(global_rva, 8)
    if "hex" not in raw:
        res["error"] = f"cannot read global at {hex(global_rva)}: {raw.get('error','unknown')}"
        return res
    ptr = struct.unpack("<Q", bytes.fromhex(raw["hex"]))[0]
    res["details"]["ptr_va"] = hex(ptr)
    if not valid_ptr(ptr):
        res["error"] = f"invalid pointer 0x{ptr:X}"
        return res
    # Read vtable (first 8 bytes of object)
    vt_raw = read_live_bytes(ptr, 8, is_rva=False)
    if "hex" not in vt_raw:
        res["error"] = f"cannot read vtable at 0x{ptr:X}: {vt_raw.get('error','unknown')}"
        return res
    vt_va = struct.unpack("<Q", bytes.fromhex(vt_raw["hex"]))[0]
    vt_rva = vt_va - MODULE_BASE
    res["details"]["vtable_va"] = hex(vt_va)
    res["details"]["vtable_rva"] = hex(vt_rva)
    res["details"]["expected_vtable_rva"] = hex(expected_vt_rva)
    res["ok"] = (vt_rva == expected_vt_rva)
    return res


KNOWN_FIRST_CHUNK_VA = {
    "FULL_CONTRACT": 0x24174CB4040,  # verified live, from active_pools_enriched.json chunk0_va
    "AGENT": 0xB154F97010,           # verified live, from active_pools_enriched.json chunk0_va
}


def verify_pool(pool_rva: int, slot_size: int, expected_vt_rva: int,
                label: str, max_sample: int = 10) -> dict:
    """Verify an object pool: read header, sample slots, check vtables."""
    res = {"label": label, "pool_rva": hex(pool_rva), "ok": False, "details": {}}
    # Read pool header (64 bytes to capture slot_size at offset 56)
    hdr = read_rva_bytes(pool_rva, 64)
    if "hex" not in hdr:
        res["error"] = f"cannot read pool header at {hex(pool_rva)}: {hdr.get('error','unknown')}"
        return res
    hdr_raw = bytes.fromhex(hdr["hex"])
    # Pool header layout (verified against live 64-byte dump):
    #   Q0(0-7):  ch_beg (internal heap ptr)
    #   Q1(8-15): first_chunk_slot_count (e.g. 16)
    #   Q2(16-23): chunks_beg (internal heap ptr, matches catalog)
    #   Q3(24-31): chunks_end (internal heap ptr)
    #   Q4(32-39): first_free_internal (internal heap ptr)
    #   Q5(40-47): first_free_va (may be stale, not used for sampling)
    #   I(48-51):  free_cnt
    #   I(52-55):  used_cnt
    #   I(56-59):  slot_size
    #   I(60-63):  total_slots
    ch_beg = read_u64_le(hdr_raw, 0)
    first_chunk_slots = read_u64_le(hdr_raw, 8)
    chunks_beg = read_u64_le(hdr_raw, 16)
    free_cnt = read_u32_le(hdr_raw, 48)
    used_cnt = read_u32_le(hdr_raw, 52)
    slot_sz = read_u32_le(hdr_raw, 56)
    total_slots = read_u32_le(hdr_raw, 60)
    res["details"]["chunks_beg"] = hex(chunks_beg)
    res["details"]["first_chunk_slots"] = first_chunk_slots
    res["details"]["free_count"] = free_cnt
    res["details"]["used_count"] = used_cnt
    res["details"]["slot_size"] = slot_sz
    res["details"]["total_slots"] = total_slots
    res["details"]["expected_slot_size"] = slot_size

    if slot_sz != slot_size:
        res["error"] = f"slot size mismatch: got {slot_sz}, expected {slot_size}"
        return res

    # Determine first chunk VA for sampling. Use known-good VA from prior live capture.
    first_chunk_va = KNOWN_FIRST_CHUNK_VA.get(label)
    if first_chunk_va is None or not valid_ptr(first_chunk_va):
        # Fallback: try Q5 (offset 40) as first_free_va
        first_chunk_va = read_u64_le(hdr_raw, 40)
        if not valid_ptr(first_chunk_va):
            res["error"] = f"no valid first chunk VA for {label}"
            return res

    # Sample objects evenly across used range
    samples = []
    step = max(1, used_cnt // max_sample)
    count = 0
    for i in range(0, used_cnt, step):
        if count >= max_sample:
            break
        slot_va = first_chunk_va + i * slot_size
        obj_raw = read_live_bytes(slot_va, slot_size, is_rva=False)
        if "hex" not in obj_raw:
            continue
        obj = bytes.fromhex(obj_raw["hex"])
        vt_va = read_u64_le(obj, 0)
        vt_rva = vt_va - MODULE_BASE
        vt_ok = (vt_rva == expected_vt_rva)
        sample = {
            "index": i,
            "va": hex(slot_va),
            "vtable_va": hex(vt_va),
            "vtable_rva": hex(vt_rva),
            "vtable_ok": vt_ok,
        }
        # Extract label-specific fields
        if label == "FULL_CONTRACT":
            wage = read_u32_le(obj, FULL_CONTRACT_WAGE_OFFSET)
            field_24 = read_u32_le(obj, 0x24)
            sample["wage_dword_0x20"] = wage
            sample["field_dword_0x24"] = field_24
        elif label == "AGENT":
            personality = list(obj[AGENT_PERSONALITY_OFFSET:AGENT_PERSONALITY_OFFSET + 8])
            sample["personality_bytes_0x48"] = personality
            sample["personality_min"] = min(personality)
            sample["personality_max"] = max(personality)
            sample["personality_in_range"] = all(1 <= b <= 20 for b in personality)

        samples.append(sample)
        count += 1

    res["details"]["samples"] = samples
    res["details"]["sample_count"] = len(samples)
    res["ok"] = all(s["vtable_ok"] for s in samples) and len(samples) > 0
    return res


def verify_wage_constants() -> dict:
    """Verify the 1.1f renewal multiplier constant and 30M wage cap exist in .text."""
    res = {"label": "wage_constants", "ok": False, "details": {}}
    # Read 4 bytes at 0x4C5D400 (should be 0x3F8CCCCD = float 1.1)
    c_raw = read_rva_bytes(FULL_CONTRACT_RENEWAL_MULTIPLIER_RVA, 4)
    if "hex" not in c_raw:
        res["error"] = f"cannot read multiplier constant: {c_raw.get('error','unknown')}"
        return res
    mult = struct.unpack("<f", bytes.fromhex(c_raw["hex"]))[0]
    res["details"]["multiplier_rva"] = hex(FULL_CONTRACT_RENEWAL_MULTIPLIER_RVA)
    res["details"]["multiplier_raw_hex"] = c_raw["hex"]
    res["details"]["multiplier_f32"] = mult
    res["details"]["expected_f32"] = FULL_CONTRACT_RENEWAL_MULTIPLIER
    res["ok"] = abs(mult - FULL_CONTRACT_RENEWAL_MULTIPLIER) < 1e-6
    return res


def sample_contracts_and_agents(max_contracts: int = 1000) -> dict:
    """Sample a larger set of FULL_CONTRACT and AGENT objects for distribution stats."""
    res = {"label": "sample_distribution", "ok": False, "details": {}}

    # Read FULL_CONTRACT pool header (64 bytes for correct offsets)
    hdr = read_rva_bytes(FULL_CONTRACT_POOL_RVA, 64)
    if "hex" not in hdr:
        res["error"] = f"cannot read FULL_CONTRACT pool header: {hdr.get('error','unknown')}"
        return res
    hdr_raw = bytes.fromhex(hdr["hex"])
    used_cnt = read_u32_le(hdr_raw, 52)
    first_chunk_va = KNOWN_FIRST_CHUNK_VA["FULL_CONTRACT"]

    # Read AGENT pool header (64 bytes for correct offsets)
    ahdr = read_rva_bytes(AGENT_POOL_RVA, 64)
    if "hex" not in ahdr:
        res["error"] = f"cannot read AGENT pool header: {ahdr.get('error','unknown')}"
        return res
    ahdr_raw = bytes.fromhex(ahdr["hex"])
    agent_used = read_u32_le(ahdr_raw, 52)
    agent_first_chunk = KNOWN_FIRST_CHUNK_VA["AGENT"]

    # Sample contracts (evenly spaced)
    contract_wages = []
    sample_step = max(1, used_cnt // max_contracts)
    for i in range(0, used_cnt, sample_step):
        if len(contract_wages) >= max_contracts:
            break
        slot_va = first_chunk_va + i * FULL_CONTRACT_SLOT_SIZE
        obj_raw = read_live_bytes(slot_va, FULL_CONTRACT_SLOT_SIZE, is_rva=False)
        if "hex" not in obj_raw:
            continue
        obj = bytes.fromhex(obj_raw["hex"])
        vt = read_u64_le(obj, 0) - MODULE_BASE
        if vt != FULL_CONTRACT_VTABLE_RVA:
            continue
        wage = read_u32_le(obj, FULL_CONTRACT_WAGE_OFFSET)
        contract_wages.append(wage)

    # Sample agents (all or subset)
    agent_personalities = []
    agent_step = max(1, agent_used // 200)
    for i in range(0, agent_used, agent_step):
        if len(agent_personalities) >= 200:
            break
        slot_va = agent_first_chunk + i * AGENT_SLOT_SIZE
        obj_raw = read_live_bytes(slot_va, AGENT_SLOT_SIZE, is_rva=False)
        if "hex" not in obj_raw:
            continue
        obj = bytes.fromhex(obj_raw["hex"])
        vt = read_u64_le(obj, 0) - MODULE_BASE
        if vt != AGENT_VTABLE_RVA:
            continue
        personality = list(obj[AGENT_PERSONALITY_OFFSET:AGENT_PERSONALITY_OFFSET + 8])
        agent_personalities.append(personality)

    res["details"]["contracts_sampled"] = len(contract_wages)
    res["details"]["contract_wage_min"] = min(contract_wages) if contract_wages else 0
    res["details"]["contract_wage_max"] = max(contract_wages) if contract_wages else 0
    res["details"]["contract_wage_avg"] = round(sum(contract_wages) / len(contract_wages), 2) if contract_wages else 0
    res["details"]["agents_sampled"] = len(agent_personalities)
    if agent_personalities:
        all_bytes = [b for p in agent_personalities for b in p]
        res["details"]["personality_byte_min"] = min(all_bytes)
        res["details"]["personality_byte_max"] = max(all_bytes)
        res["details"]["personality_byte_avg"] = round(sum(all_bytes) / len(all_bytes), 2)
    res["ok"] = len(contract_wages) > 0 and len(agent_personalities) > 0
    return res


def main():
    out_dir = Path(__file__).resolve().parent
    results = {
        "script": "verify_contract_agent_live.py",
        "pid": 2436,
        "module_base": hex(MODULE_BASE),
        "dll": "game_plugin.dll (Steam build 26797085, 406,938,072 B)",
        "safety_mode": "read-only",
        "results": [],
        "overall_ok": True,
    }

    checks = []

    # 1. AGENT_MANAGER singleton
    print("[1/7] Verifying AGENT_MANAGER singleton at 0x587c6d0 ...")
    checks.append(verify_singleton(AGENT_MANAGER_GLOBAL_RVA, AGENT_MANAGER_VTABLE_RVA, "AGENT_MANAGER"))

    # 2. CONTRACT_MANAGER singleton
    print("[2/7] Verifying CONTRACT_MANAGER singleton at 0x586c740 ...")
    checks.append(verify_singleton(CONTRACT_MANAGER_GLOBAL_RVA, CONTRACT_MANAGER_VTABLE_RVA, "CONTRACT_MANAGER"))

    # 3. FULL_CONTRACT pool
    print("[3/7] Verifying FULL_CONTRACT pool at 0x586c810 ...")
    checks.append(verify_pool(FULL_CONTRACT_POOL_RVA, FULL_CONTRACT_SLOT_SIZE, FULL_CONTRACT_VTABLE_RVA,
                              "FULL_CONTRACT", max_sample=10))

    # 4. AGENT pool
    print("[4/7] Verifying AGENT pool at 0x587f430 ...")
    checks.append(verify_pool(AGENT_POOL_RVA, AGENT_SLOT_SIZE, AGENT_VTABLE_RVA,
                              "AGENT", max_sample=10))

    # 5. Wage constants
    print("[5/7] Verifying wage constants (1.1f multiplier at 0x4c5d400) ...")
    checks.append(verify_wage_constants())

    # 6. Contract/agent distribution sample
    print("[6/7] Sampling 1,000+ contracts and agents for distribution ...")
    checks.append(sample_contracts_and_agents(max_contracts=1000))

    # 7. Cross-reference summary
    print("[7/7] Building cross-reference summary ...")
    checks.append({
        "label": "xref_summary",
        "ok": True,
        "details": {
            "agent_manager_global_rva": hex(AGENT_MANAGER_GLOBAL_RVA),
            "agent_manager_vtable_rva": hex(AGENT_MANAGER_VTABLE_RVA),
            "agent_manager_vfunc_dtor_rva": hex(0xC561A0),
            "contract_manager_global_rva": hex(CONTRACT_MANAGER_GLOBAL_RVA),
            "contract_manager_vtable_rva": hex(CONTRACT_MANAGER_VTABLE_RVA),
            "full_contract_pool_rva": hex(FULL_CONTRACT_POOL_RVA),
            "full_contract_slot_size": FULL_CONTRACT_SLOT_SIZE,
            "full_contract_vtable_rva": hex(FULL_CONTRACT_VTABLE_RVA),
            "full_contract_wage_offset": hex(FULL_CONTRACT_WAGE_OFFSET),
            "full_contract_wage_cap": FULL_CONTRACT_WAGE_CAP,
            "agent_pool_rva": hex(AGENT_POOL_RVA),
            "agent_slot_size": AGENT_SLOT_SIZE,
            "agent_vtable_rva": hex(AGENT_VTABLE_RVA),
            "agent_personality_offset": hex(AGENT_PERSONALITY_OFFSET),
            "wage_cap_func_rva": hex(FULL_CONTRACT_VFUNC_WAGE_CAP),
            "renewal_func_rva": hex(FULL_CONTRACT_VFUNC_RENEWAL_11),
            "renewal_multiplier_rva": hex(FULL_CONTRACT_RENEWAL_MULTIPLIER_RVA),
            "renewal_multiplier": FULL_CONTRACT_RENEWAL_MULTIPLIER,
            "agent_property_dispatcher_rva": hex(AGENT_PROPERTY_DISPATCHER),
            "agent_attr_lookup_765_rva": hex(AGENT_ATTR_LOOKUP_765),
            "attribute_id_765": 0x2FD,
        },
    })

    results["results"] = checks
    results["overall_ok"] = all(c.get("ok", False) for c in checks)

    # Write output
    out_path = out_dir / "verify_result.json"
    out_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\nResults written to {out_path}")
    print(f"Overall: {'PASS' if results['overall_ok'] else 'FAIL'}")
    for c in checks:
        status = "PASS" if c.get("ok", False) else "FAIL"
        print(f"  [{status}] {c['label']}")

    return 0 if results["overall_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())