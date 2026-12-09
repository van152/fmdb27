#!/usr/bin/env python3
"""
T28 Live Read-Only Verification Script for FM27
================================================
Read-only verification of TARGET_DATA (0x587EA90), PLAYER_STATS (0x58841E8),
and FULL_PLAYER_STATS_ARRAY (0x588CD10) pools on fm.exe PID 2436.

Safety: Read-only OpenProcess (PROCESS_VM_READ | PROCESS_QUERY_INFORMATION).
No debugger, no breakpoints, no thread suspension, no writes, no full dump.

Outputs: verify_result.json in the same directory.
"""

import json
import struct
import sys
from pathlib import Path

# Add scripts dir to path so we can import the live broker
SCRIPTS_DIR = Path(r"<fm27game>/scripts")
sys.path.insert(0, str(SCRIPTS_DIR))

from t25_live_broker import connect_fm, read_u64, read_u32, valid_ptr  # noqa: E402

# Pool RVAs from game_plugin.dll data section
POOL_TARGET_DATA = 0x587EA90
POOL_PLAYER_STATS = 0x58841E8
POOL_FULL_PLAYER_STATS_ARRAY = 0x588CD10

# Pool header format: QWORD x6, DWORD x4 = 64 bytes
POOL_HEADER_FMT = "<QQQQQQIIII"
POOL_HEADER_SIZE = 64

SAMPLE_COUNT = 500


def parse_pool_header(mem, base, rva):
    """Read and parse a 64-byte pool header from live memory."""
    addr = base + rva
    raw = mem.read_bytes(addr, POOL_HEADER_SIZE)
    if not raw or len(raw) < POOL_HEADER_SIZE:
        return None
    vals = struct.unpack_from(POOL_HEADER_FMT, raw, 0)
    return {
        "rva": hex(rva),
        "va": hex(addr),
        "chunks_beg": hex(vals[0]),
        "chunks_end": hex(vals[1]),
        "chunks_cap": hex(vals[2]),
        "first_free": hex(vals[3]),
        "unk1": hex(vals[4]),
        "unk2": hex(vals[5]),
        "free_cnt": vals[6],
        "used_cnt": vals[7],
        "slot_size": vals[8],
        "first_chunk": vals[9],
    }


def read_record(mem, addr, size):
    """Read a single record of `size` bytes from `addr`. Returns bytes or None."""
    raw = mem.read_bytes(addr, size)
    if not raw or len(raw) < size:
        return None
    return raw


def u32_at(data, off):
    if off + 4 > len(data):
        return 0
    return struct.unpack_from("<I", data, off)[0]


def u64_at(data, off):
    if off + 8 > len(data):
        return 0
    return struct.unpack_from("<Q", data, off)[0]


def f32_at(data, off):
    if off + 4 > len(data):
        return None
    return struct.unpack_from("<f", data, off)[0]


def analyze_target_data(mem, chunks_beg, slot_size, count_groups):
    """Analyze TARGET_DATA records.

    Slots are 8 bytes each. AI target records are 6-slot groups (48 bytes).
    The first slots of the first chunk contain a "TARGET_DATA" ASCII signature,
    so we skip the first 3 slots (signature + null terminator) before reading groups.
    """
    SIGNATURE_SLOTS = 3  # Skip "TARGET_DATA\0" signature at start of chunk
    domain = {
        "score_or_value": [],
        "date_upper": [],
        "flags_lower": [],
        "entity_ptr_1_null": 0,
        "entity_ptr_2_null": 0,
    }
    groups = []
    slots_read = 0

    for gi in range(count_groups):
        base_slot = SIGNATURE_SLOTS + gi * 6
        group_vals = []
        valid = True
        for si in range(6):
            slot_addr = chunks_beg + (base_slot + si) * slot_size
            raw = read_record(mem, slot_addr, slot_size)
            if raw is None:
                valid = False
                break
            v = struct.unpack_from("<Q", raw, 0)[0]
            group_vals.append(v)
            slots_read += 1
        if not valid:
            break

        groups.append({
            "group_index": gi,
            "target_hash_or_id": hex(group_vals[0]),
            "date_packed_flags": hex(group_vals[1]),
            "score_or_value": group_vals[2],
            "entity_ptr_1": hex(group_vals[3]),
            "entity_ptr_2": hex(group_vals[4]),
            "null_or_padding": hex(group_vals[5]),
        })
        domain["score_or_value"].append(group_vals[2])
        date_upper = (group_vals[1] >> 32) & 0xFFFFFFFF
        flags_lower = group_vals[1] & 0xFFFFFFFF
        domain["date_upper"].append(date_upper)
        domain["flags_lower"].append(flags_lower)
        if group_vals[3] == 0:
            domain["entity_ptr_1_null"] += 1
        if group_vals[4] == 0:
            domain["entity_ptr_2_null"] += 1

    def domain_stats(values):
        if not values:
            return {"min": None, "max": None, "count": 0}
        return {"min": min(values), "max": max(values), "count": len(values)}

    stats = {
        "total_groups": len(groups),
        "slots_read": slots_read,
        "groups_sampled": groups[:10],
        "score_domain": domain_stats(domain["score_or_value"]),
        "date_upper_domain": domain_stats(domain["date_upper"]),
        "flags_lower_domain": domain_stats(domain["flags_lower"]),
        "entity_ptr_1_null_count": domain["entity_ptr_1_null"],
        "entity_ptr_2_null_count": domain["entity_ptr_2_null"],
    }
    return stats


def analyze_player_stats(mem, chunks_beg, slot_size, count_records):
    """Analyze PLAYER_STATS records (32 bytes each).

    Record[0] contains the pool signature "PLAYER_STAT\0" at offset 0,
    so we start reading from record index 1.
    """
    domain = {
        "minutes": [],
        "goals": [],
        "assists": [],
        "yellow_cards": [],
        "red_cards": [],
        "rating_float": [],
        "player_ptr_null": 0,
        "stat_type_ids": [],
        "team_comp_ids": [],
    }

    parsed = []
    for i in range(count_records):
        rec_addr = chunks_beg + (i + 1) * slot_size  # skip signature record[0]
        raw = read_record(mem, rec_addr, slot_size)
        if raw is None:
            break

        parsed.append({
            "record_index": i,
            "stat_id_or_hash": hex(u32_at(raw, 0x00)),
            "minutes_played": u32_at(raw, 0x04),
            "goals": u32_at(raw, 0x08),
            "assists": u32_at(raw, 0x0C),
            "yellow_cards": u32_at(raw, 0x10),
            "red_cards": u32_at(raw, 0x14),
            "player_object_ptr": hex(u64_at(raw, 0x10)) if u64_at(raw, 0x10) and u64_at(raw, 0x10) != 0 else None,
            "stat_type_id": hex(u32_at(raw, 0x18)),
            "team_or_comp_id": hex(u32_at(raw, 0x1C)),
        })

        m = u32_at(raw, 0x04)
        g = u32_at(raw, 0x08)
        a = u32_at(raw, 0x0C)
        y = u32_at(raw, 0x10)
        r = u32_at(raw, 0x14)

        # Filter out signature/garbage records (minutes > 100000 is likely garbage)
        if m < 100000:
            domain["minutes"].append(m)
        if g < 1000:
            domain["goals"].append(g)
        if a < 1000:
            domain["assists"].append(a)
        if y < 100:
            domain["yellow_cards"].append(y)
        if r < 100:
            domain["red_cards"].append(r)

        # Try interpreting first DWORD as float (rating)
        try:
            fval = struct.unpack("<f", struct.pack("<I", u32_at(raw, 0x00) or 0))[0]
            if 0.0 < fval < 100.0 and not (fval != fval):  # not NaN
                domain["rating_float"].append(round(fval, 2))
        except Exception:
            pass

        ptr = u64_at(raw, 0x18)
        if ptr is None or ptr == 0:
            domain["player_ptr_null"] += 1

        domain["stat_type_ids"].append(u32_at(raw, 0x20) or 0)
        domain["team_comp_ids"].append(u32_at(raw, 0x24) or 0)

    def domain_stats(values):
        if not values:
            return {"min": None, "max": None, "count": 0}
        return {"min": min(values), "max": max(values), "count": len(values)}

    stats = {
        "total_records": len(parsed),
        "records_sampled": parsed[:10],
        "minutes_domain": domain_stats(domain["minutes"]),
        "goals_domain": domain_stats(domain["goals"]),
        "assists_domain": domain_stats(domain["assists"]),
        "yellow_cards_domain": domain_stats(domain["yellow_cards"]),
        "red_cards_domain": domain_stats(domain["red_cards"]),
        "rating_float_domain": domain_stats(domain["rating_float"]),
        "player_ptr_null_count": domain["player_ptr_null"],
        "stat_type_id_domain": domain_stats(domain["stat_type_ids"]),
        "team_comp_id_domain": domain_stats(domain["team_comp_ids"]),
    }
    return stats


def analyze_full_player_stats(mem, chunks_beg, slot_size, count_records):
    """Analyze FULL_PLAYER_STATS_ARRAY records (136 bytes each).

    Record[0] contains the pool signature "FULL_PLAYER_STATS_YAR\0" at offset 0,
    so we start reading from record index 1.
    """
    domain = {
        "xg_raw": [],
        "rating_f32": [],
        "value_f32": [],
        "value_f32_b": [],
        "player_ptr_null": 0,
        "count_or_index": [],
    }

    parsed = []
    for i in range(count_records):
        rec_addr = chunks_beg + (i + 1) * slot_size  # skip signature record[0]
        raw = read_record(mem, rec_addr, slot_size)
        if raw is None:
            break

        parsed.append({
            "record_index": i,
            "full_stats_ptr_1": hex(u64_at(raw, 0x00)),
            "full_stats_ptr_2": hex(u64_at(raw, 0x08)),
            "stat_id_a": hex(u32_at(raw, 0x10)),
            "stat_id_b": hex(u32_at(raw, 0x14)),
            "xg_raw": u32_at(raw, 0x18),
            "xg_flags": hex(u32_at(raw, 0x1C)),
            "ptr_to_player_or_stats": hex(u64_at(raw, 0x20)) if u64_at(raw, 0x20) and u64_at(raw, 0x20) != 0 else None,
            "stat_id_c": hex(u32_at(raw, 0x30)),
            "stat_id_d": hex(u32_at(raw, 0x34)),
            "rating_f32": round(f32_at(raw, 0x38), 2) if f32_at(raw, 0x38) is not None else None,
            "rating_flags": hex(u32_at(raw, 0x3C)),
            "value_f32": round(f32_at(raw, 0x40), 2) if f32_at(raw, 0x40) is not None else None,
            "packed_a": hex(u32_at(raw, 0x44)),
            "packed_b": hex(u32_at(raw, 0x48)),
            "packed_c": hex(u32_at(raw, 0x4C)),
            "player_ptr": hex(u64_at(raw, 0x50)) if u64_at(raw, 0x50) and u64_at(raw, 0x50) != 0 else None,
            "stat_id_e": hex(u32_at(raw, 0x58)),
            "stat_id_f": hex(u32_at(raw, 0x5C)),
            "value_f32_b": round(f32_at(raw, 0x60), 2) if f32_at(raw, 0x60) is not None else None,
            "packed_d": hex(u32_at(raw, 0x64)),
            "packed_e": hex(u32_at(raw, 0x68)),
            "count_or_index": u32_at(raw, 0x6C),
        })

        xg = u32_at(raw, 0x18)
        if xg and xg < 1000000:
            domain["xg_raw"].append(xg)

        rv = f32_at(raw, 0x38)
        if rv is not None and 0.0 < rv < 100.0 and not (rv != rv):
            domain["rating_f32"].append(round(rv, 2))

        vf = f32_at(raw, 0x40)
        if vf is not None and 0.0 < vf < 1000.0 and not (vf != vf):
            domain["value_f32"].append(round(vf, 2))

        vfb = f32_at(raw, 0x60)
        if vfb is not None and 0.0 < vfb < 1000.0 and not (vfb != vfb):
            domain["value_f32_b"].append(round(vfb, 2))

        ptr = u64_at(raw, 0x50)
        if ptr is None or ptr == 0:
            domain["player_ptr_null"] += 1

        domain["count_or_index"].append(u32_at(raw, 0x6C) or 0)

    def domain_stats(values):
        if not values:
            return {"min": None, "max": None, "count": 0}
        return {"min": min(values), "max": max(values), "count": len(values)}

    stats = {
        "total_records": len(parsed),
        "records_sampled": parsed[:10],
        "xg_raw_domain": domain_stats(domain["xg_raw"]),
        "rating_f32_domain": domain_stats(domain["rating_f32"]),
        "value_f32_domain": domain_stats(domain["value_f32"]),
        "value_f32_b_domain": domain_stats(domain["value_f32_b"]),
        "player_ptr_null_count": domain["player_ptr_null"],
        "count_or_index_domain": domain_stats(domain["count_or_index"]),
    }
    return stats


def main():
    out_dir = Path(__file__).resolve().parent
    result = {
        "script": "verify_stats_targets_live.py",
        "target_pid": 2436,
        "target_process": "fm.exe",
        "read_only": True,
        "sample_count": SAMPLE_COUNT,
    }

    pid, mod, prof, mem = connect_fm(2436)
    base = mod.base

    try:
        # --- TARGET_DATA ---
        print("[*] Reading TARGET_DATA pool header at RVA 0x587EA90...")
        td_header = parse_pool_header(mem, base, POOL_TARGET_DATA)
        result["target_data_header"] = td_header
        print(f"    used_cnt={td_header['used_cnt']} slot_size={td_header['slot_size']} chunks_beg={td_header['chunks_beg']}")

        td_chunks_beg = int(td_header["chunks_beg"], 16)
        result["target_data_analysis"] = analyze_target_data(mem, td_chunks_beg, td_header["slot_size"], SAMPLE_COUNT)
        print(f"    Analyzed {result['target_data_analysis']['total_groups']} target groups")

        # --- PLAYER_STATS ---
        print("[*] Reading PLAYER_STATS pool header at RVA 0x58841E8...")
        ps_header = parse_pool_header(mem, base, POOL_PLAYER_STATS)
        result["player_stats_header"] = ps_header
        print(f"    used_cnt={ps_header['used_cnt']} slot_size={ps_header['slot_size']} chunks_beg={ps_header['chunks_beg']}")

        ps_chunks_beg = int(ps_header["chunks_beg"], 16)
        result["player_stats_analysis"] = analyze_player_stats(mem, ps_chunks_beg, ps_header["slot_size"], SAMPLE_COUNT)
        print(f"    Analyzed {result['player_stats_analysis']['total_records']} records")

        # --- FULL_PLAYER_STATS_ARRAY ---
        print("[*] Reading FULL_PLAYER_STATS_ARRAY pool header at RVA 0x588CD10...")
        fps_header = parse_pool_header(mem, base, POOL_FULL_PLAYER_STATS_ARRAY)
        result["full_player_stats_array_header"] = fps_header
        print(f"    used_cnt={fps_header['used_cnt']} slot_size={fps_header['slot_size']} chunks_beg={fps_header['chunks_beg']}")

        fps_chunks_beg = int(fps_header["chunks_beg"], 16)
        result["full_player_stats_array_analysis"] = analyze_full_player_stats(mem, fps_chunks_beg, fps_header["slot_size"], SAMPLE_COUNT)
        print(f"    Analyzed {result['full_player_stats_array_analysis']['total_records']} records")

        # Cross-validation: used_cnt from header matches expected
        expected = {
            "TARGET_DATA": 151811,
            "PLAYER_STATS": 149974,
            "FULL_PLAYER_STATS_ARRAY": 131446,
        }
        result["cross_validation"] = {
            "target_data_used_matches": td_header["used_cnt"] == expected["TARGET_DATA"],
            "player_stats_used_matches": ps_header["used_cnt"] == expected["PLAYER_STATS"],
            "full_player_stats_array_used_matches": fps_header["used_cnt"] == expected["FULL_PLAYER_STATS_ARRAY"],
            "expected": expected,
            "actual": {
                "TARGET_DATA": td_header["used_cnt"],
                "PLAYER_STATS": ps_header["used_cnt"],
                "FULL_PLAYER_STATS_ARRAY": fps_header["used_cnt"],
            },
        }
        result["all_passed"] = all(result["cross_validation"].values())

        # Write result
        out_path = out_dir / "verify_result.json"
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2)

        print(f"\n[+] Verification result written to {out_path}")
        print(f"[+] All cross-validations passed: {result['all_passed']}")

    finally:
        mem.close()


if __name__ == "__main__":
    main()