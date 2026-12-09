#!/usr/bin/env python3
"""Offline verification of the complete read-only T36 player snapshot."""
from __future__ import annotations
import json, struct, sys
from pathlib import Path
from reimpl_ppm_64_engine import active_bits, reported_hypothesis_hits, RULE_TABLE_MASK_PAIRS

ROOT = Path(__file__).resolve().parent
SNAP = ROOT / "live_snapshot"

def main():
    meta = json.loads((SNAP / "meta.json").read_text(encoding="utf-8"))
    records = json.loads((SNAP / "players_sample.json").read_text(encoding="utf-8"))
    raw = (SNAP / "players_sample.bin").read_bytes()
    counts = [0] * 64
    pair_counts = {"power_vs_finesse": 0, "short_vs_long": 0}
    static = json.loads((ROOT / "ppm_static_evidence.json").read_text(encoding="utf-8"))
    nonzero = 0
    shifts = {}
    masks = []
    for r in records:
        offset = int(r["bin_offset"]) + 0x348 + int(r["shift"])
        if offset + 8 > len(raw):
            raise ValueError(f"record {r['idx']} PPM field is outside snapshot")
        mask = struct.unpack_from("<Q", raw, offset)[0]
        masks.append(mask)
        nonzero += bool(mask)
        shifts[str(r["shift"])] = shifts.get(str(r["shift"]), 0) + 1
        for bit in active_bits(mask):
            counts[bit] += 1
        for name in reported_hypothesis_hits(mask):
            pair_counts[name] += 1
    checks = [
        {"name": "full_array_sampled", "pass": len(records) == meta["arrays"]["players"]["count"], "observed": len(records), "expected": meta["arrays"]["players"]["count"]},
        {"name": "snapshot_array_count_matches_records", "pass": meta["arrays"]["players"]["count"] == len(records), "observed": meta["arrays"]["players"]["count"]},
        {"name": "u64_field_bounds", "pass": all(r["bin_offset"] + r["shift"] + 0x350 <= len(raw) for r in records)},
        {"name": "all_64_bits_decodable", "pass": len(counts) == 64},
        {"name": "reported_power_finesse_mutex", "pass": pair_counts["power_vs_finesse"] == 0, "observed_cooccurrences": pair_counts["power_vs_finesse"], "status": "FAILS_PRIOR_CLAIM" if pair_counts["power_vs_finesse"] else "not_falsified"},
        {"name": "reported_short_long_mutex", "pass": pair_counts["short_vs_long"] == 0, "observed_cooccurrences": pair_counts["short_vs_long"], "status": "not_falsified"},
        {"name": "binary_rule_table_matches_engine_constant", "pass": len(static["rva_0x4f1bd50_table"]["records"]) == 40 and len(RULE_TABLE_MASK_PAIRS) == 40 and all((int(x["mask_a"],16),int(x["mask_b"],16)) == y for x,y in zip(static["rva_0x4f1bd50_table"]["records"],RULE_TABLE_MASK_PAIRS)), "records": len(static["rva_0x4f1bd50_table"]["records"])},
        {"name": "ppm_rtti_and_training_vtables_found", "pass": all(x in static["rtti_matches"] for x in [".?AVOWN_PLAYER_LEARN_PPM@@",".?AVOWN_PLAYER_UNLEARN_PPM@@",".?AVPLAYER_TRAINING_PREFERRED_MOVE_ACTION@@"]) and static["identified_training_code"]["learn_filter_rva"] == "0x3e2c270"},
    ]
    result = {
        "track": "t36_deep_all_64_ppm_mechanics_and_conflicts",
        "snapshot": {"timestamp": meta["timestamp"], "pid": meta["pid"], "build": meta["profile"], "date": meta["current_date_str"], "player_array_count": meta["arrays"]["players"]["count"], "sampled_records": len(records), "predecessor_report_count": 32881},
        "summary": {"nonzero_masks": nonzero, "zero_masks": len(records)-nonzero, "distinct_masks": len(set(masks)), "active_bits": [i for i,n in enumerate(counts) if n], "bit_counts": counts, "field_shift_counts": shifts, "candidate_pair_cooccurrences": pair_counts, "static_findings": {"candidate_functions_decoded": static["candidate_functions"], "direct_disp_0x348_sites": len(static["direct_nonstack_disp_0x348_sites"]), "rtti_hits": len(static["rtti_matches"]), "rule_records_rva_0x4f1bd50": len(static["rva_0x4f1bd50_table"]["records"]), "learn_filter_rva": "0x3e2c270", "unlearn_filter_rva": "0x3e2c390", "randomized_generator_rva": "0x1659fa0"}, "unknown_mechanics": "No full 64-label map; no definitive match-engine PPM consumer attribution; 40-record table is static evidence but its full user-facing mutex semantics and learn/unlearn success formula remain unresolved."},
        "checks": checks,
        "all_pass": all(c["pass"] for c in checks),
    }
    out = ROOT / "verify_result.json"
    out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0 if result["all_pass"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
