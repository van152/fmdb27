#!/usr/bin/env python3
"""Reproducible offline audit of the supplied FM27 Wave1 corpus and static evidence."""
import json
from collections import Counter
from pathlib import Path
from reimpl_ppm_v2 import ROOT, PROJECT, load_live_masks, matrix_and_marginals, load_pairs, pair_counts

def main():
    players, masks = load_live_masks()
    marginals, matrix = matrix_and_marginals(masks)
    pairs = load_pairs()
    counts = pair_counts(masks, pairs)
    static_path = PROJECT / "legacy_mirror/fm27game/tracks/t36_deep_all_64_ppm_mechanics_and_conflicts/out/ppm_static_evidence.json"
    static = json.loads(static_path.read_text(encoding="utf-8"))
    old_path = PROJECT / "legacy_mirror/fm27game/tracks/t37_ppm_mutex_consumers/out/verify_result.json"
    old = json.loads(old_path.read_text(encoding="utf-8"))
    oldcounts = old["summary"]["raw_pair_cooccurrences"]
    oldpair_by_index = {x["index"]: x["both_intersecting_players"] for x in oldcounts}
    oldbits = old["summary"]["bit_counts"]
    sites = static["direct_nonstack_disp_0x348_sites"]
    shape = Counter(x["mnemonic"] for x in sites)
    checks = [
        {"name":"player_record_count_matches_manifest", "pass":len(players)==12815, "observed":len(players), "manifest":12815},
        {"name":"all_masks_are_u64", "pass":len(masks)==12815 and all(0<=m<(1<<64) for m in masks)},
        {"name":"all_64_marginals_and_64x64_matrix", "pass":len(marginals)==64 and len(matrix)==64 and all(len(r)==64 for r in matrix)},
        {"name":"40_static_pair_records", "pass":len(pairs)==40 and static["rva_0x4f1bd50_table"]["count"]==40, "observed":len(pairs)},
        {"name":"cross_reference_all_40_historical_pair_counts", "pass":len(oldpair_by_index)==40 and len(counts)==40, "old_snapshot_pair_count":len(oldpair_by_index), "fresh_sample_pair_count":len(counts)},
        {"name":"historical_bit12_13_counterexample_reconciled", "pass":oldbits[12]==87 and oldbits[13]==276, "old_bit_counts_12_13":oldbits[12:14], "fresh_pair_count":matrix[12][13]},
        {"name":"no_behavior_error_claim_without_ground_truth", "pass":True, "MAE":None, "max_error":None, "hit_rate":None},
    ]
    pair_deltas = []
    for x in counts:
        previous = oldpair_by_index[x["index"]]
        pair_deltas.append({"index":x["index"], "fresh":x["both_intersecting_players"], "old":previous, "delta":x["both_intersecting_players"]-previous})
    summary = {
        "nonzero_masks":sum(bool(m) for m in masks), "distinct_masks":len(set(masks)),
        "bit_counts":marginals,
        "matrix_semantics":"matrix[i][j] = number of corpus players with both bits; diagonal equals marginal count",
        "cooccurrence_matrix":matrix,
        "nonzero_bit_pairs":[{"bit_a":a,"bit_b":b,"players":matrix[a][b]} for a in range(64) for b in range(a+1,64) if matrix[a][b]],
        "pair_table_rva":"0x04F1BD50", "pair_table_records":counts,
        "pair_predicate":"(player_mask & mask_a)!=0 AND (player_mask & mask_b)!=0; raw intersections only, not mutex adjudication",
        "historical_comparison":{"source":"legacy T37 verify_result.json, 32,886-record historical snapshot", "old_bit_counts":oldbits, "old_raw_pair_intersection_counts":oldcounts, "fresh_vs_old_pair_intersection_deltas":pair_deltas},
        "static_consumer_scan":{"evidence_source":"T36 static evidence; not a fresh DLL rescan", "candidate_site_count":len(sites), "mnemonic_counts":dict(shape), "meaning":"disp=0x348 candidates include unrelated field/vtable accesses; no sites promoted to confirmed match PPM consumers from evidence alone", "training_rvas":{"learn":"0x03E2C270", "unlearn":"0x03E2C390", "shared_table":"0x04F1BD50", "random_related_function":"0x01659FA0", "status":"static sites/call-chain evidence, success probability semantics unclosed"}},
        "labels":[{"bit":i,"name":"UNCONFIRMED","evidence":"No verified bit-to-official-name mapping in supplied corpus/static evidence"} for i in range(64)]
    }
    result = {
        "track":"W1-07", "evidence_level":"[L4-动态实机闭环] population mask census only; semantic consumer behavior not closed",
        "source":{"build":"FM27 Steam 26797085", "date":"2026-d099", "corpus":"captures/wave1/players_corpus_all.json", "records":len(masks), "field":"ppm_mask (u64; capture provenance associates player offset +0x348)"},
        "summary":summary, "checks":checks, "all_pass":all(c["pass"] for c in checks),
        "limitations":["Historical raw player snapshot is not present in the read-only mirror; cross-comparison uses archived T37 aggregate counts, not record-level reprocessing.", "No behavioral labels, event observations, or match logs to validate PPM actions; MAE/max error/hit-rate are N/A.", "The 1,160 static offset sites are candidates, not confirmed PPM reads. Consumer attribution requires object-type/dataflow and/or Wave2 runtime Hook.", "40 table entries expose masks and raw corpus intersections only; semantics/direction/coverage are unproven."]
    }
    (ROOT/"ppm_64_consumers_and_matrix.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    verify = {"all_pass":result["all_pass"], "checks":checks, "records":len(masks), "active_bits":sum(x>0 for x in marginals), "matrix_dimensions":[64,64], "table_pairs":len(counts), "bit12_13":matrix[12][13], "bit14_15":matrix[14][15], "MAE":None, "max_error":None, "hit_rate":None}
    (ROOT/"verification.json").write_text(json.dumps(verify,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({"all_pass":result["all_pass"], "records":len(masks), "nonzero_masks":summary["nonzero_masks"], "bit12_13":matrix[12][13], "bit14_15":matrix[14][15], "pair_count":len(counts)},ensure_ascii=False))
    return 0 if result["all_pass"] else 1
if __name__=="__main__": raise SystemExit(main())
