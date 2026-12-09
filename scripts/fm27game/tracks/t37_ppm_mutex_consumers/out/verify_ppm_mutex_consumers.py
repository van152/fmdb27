#!/usr/bin/env python3
"""Offline T37 census verifier; consumes only the archived T36 read-only snapshot."""
import json
from collections import Counter
from pathlib import Path
from reimpl_ppm_mutex_consumers import (ROOT, PREV, SNAP, active_bits,
    cooccurrence_matrix, evaluate_raw_pair, load_snapshot_masks, load_static_pairs)

def main():
    meta = json.loads((SNAP / "meta.json").read_text(encoding="utf-8"))
    evidence = json.loads((PREV / "ppm_static_evidence.json").read_text(encoding="utf-8"))
    masks = load_snapshot_masks()
    matrix = cooccurrence_matrix(masks)
    pairs = load_static_pairs()
    raw_pair_counts = [sum(evaluate_raw_pair(m, p) for m in masks) for p in pairs]
    bit_counts = [sum(bool(m & (1 << b)) for m in masks) for b in range(64)]
    nonzero_cooccur = [{"bit_a": a, "bit_b": b, "players": matrix[a][b]}
                       for a in range(64) for b in range(a+1, 64) if matrix[a][b]]
    checks = [
        {"name":"snapshot_records_equal_declared_player_array","pass":len(masks)==meta["arrays"]["players"]["count"],"observed":len(masks),"expected":meta["arrays"]["players"]["count"]},
        {"name":"all_records_within_u64_range","pass":len(masks)==32886 and all(0 <= m <= (1<<64)-1 for m in masks)},
        {"name":"static_rule_table_has_40_records","pass":len(pairs)==40 and evidence["rva_0x4f1bd50_table"]["count"]==40,"count":len(pairs)},
        {"name":"prior_power_finesse_pair_recounted","pass":matrix[12][13]==11,"observed_cooccurrences":matrix[12][13],"meaning":"counterexample to reported mutex; not a validation failure of snapshot"},
        {"name":"reported_short_long_pair_recounted","pass":matrix[14][15]==0,"observed_cooccurrences":matrix[14][15],"meaning":"not falsified, mutex not proven"},
        {"name":"all_64_bit_marginals_computed","pass":len(bit_counts)==64},
        {"name":"consumer_and_probability_complete","pass":False,"reason":"T36 evidence has no fully attributed match consumers or closed learning/forgetting probability"},
    ]
    result={"track":"t37_ppm_mutex_consumers","source_snapshot":{"pid":meta["pid"],"build":meta["profile"],"date":meta["current_date_str"],"timestamp":meta["timestamp"],"records":len(masks),"read_mode":"offline archived snapshot only"},
      "summary":{"nonzero_masks":sum(bool(m) for m in masks),"distinct_masks":len(set(masks),),"bit_counts":bit_counts,"static_pair_record_count":len(pairs),"raw_pair_cooccurrences":[{"index":i,"mask_a":f"0x{a:016x}","mask_b":f"0x{b:016x}","both_intersecting_players":raw_pair_counts[i]} for i,(a,b) in enumerate(pairs)],"nonzero_bit_pair_count":len(nonzero_cooccur),"nonzero_bit_pairs":nonzero_cooccur,"matrix_diagonal":"bit counts omitted from off-diagonal matrix"},
      "metrics":{"population_reprocessed":len(masks),"coverage":"all archived player records","prediction_error":{"MAE":None,"max_error":None,"hit_rate":None,"status":"NOT_APPLICABLE: no ground-truth behavioral labels or probability model exists"}},
      "checks":checks,"all_pass":all(c["pass"] for c in checks)}
    (ROOT/"verify_result.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(json.dumps({"all_pass":result["all_pass"],"records":len(masks),"raw_rule_pairs":len(pairs),"bit12_13":matrix[12][13],"bit14_15":matrix[14][15],"consumer_complete":False},indent=2))
    return 0 if result["all_pass"] else 1
if __name__=="__main__": raise SystemExit(main())
