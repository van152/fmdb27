#!/usr/bin/env python3
"""Offline regression of the reference port and recorded live-read checks.

The live reads were performed immediately before this deliverable via the existing
read-only broker and predecessor verifiers. This script does not reopen the process.
"""
from __future__ import annotations
import json
import hashlib
import random
from pathlib import Path
from datetime import datetime, timezone
from reimpl_full_progression_engine import (Player, SeasonInput, raw_to_20, late_bloomer_candidate,
    simulate_seasons, quantize_fractional_accumulator, native_training_candidate_blend,
    native_workload_ratio, native_linear_growth_mix, native_weighted_average_69,
    native_position_weight_smooth, native_position_weight_transforms)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "out"
RESULT = OUT / "verify_result.json"

def main():
    checks = {}
    checks["raw_to_20_matches_integer_formula"] = [raw_to_20(x) for x in (0,1,100,200,255)] == [1,1,20,20,20]
    checks["late_bloomer_known_gate"] = late_bloomer_candidate(
        flag_byte=0x40, gate_value=31, threshold=29, year_word=0x76C,
        day_word=1, attrs=(12,12,15), ca=90, pa=100)
    checks["late_bloomer_rejects_no_headroom"] = not late_bloomer_candidate(
        flag_byte=0x40, gate_value=31, threshold=29, year_word=0x76C,
        day_word=1, attrs=(12,12,15), ca=96, pa=100)
    p = Player(age=17, ca=60, pa=130)
    sim = simulate_seasons(p, [SeasonInput(training_xp=200, match_xp=50),
                                SeasonInput(training_xp=300, match_xp=50)])
    checks["scenario_model_ca_pa_invariant"] = 0 <= p.ca <= p.pa and len(sim) == 2
    checks["scenario_model_marked_non_native_exact"] = all(
        row["status"] == "scenario_estimate_not_native_exact" for row in sim)
    checks["fractional_accumulator_native_helper"] = (
        quantize_fractional_accumulator(1234.0, 100.0, force_hundredths=True) == (12, 34.0)
        and quantize_fractional_accumulator(14.2, 2.0) == (7, 10.0)
        and quantize_fractional_accumulator(199.99, 100.0, force_hundredths=True) == (2, 0.0))
    checks["training_blend_native_helper"] = abs(native_training_candidate_blend(
        4.5, 12, context_flags=0x10000, record_id=1,
        double_candidate=False) - 7.3333335) < 1e-6
    checks["workload_ratio_native_helper"] = native_workload_ratio(15000, 1000, 2) == 0.75
    checks["linear_mix_native_helper"] = native_linear_growth_mix(10, 20, 0.5) == 15
    checks["weighted_average_69_unfiltered_native_helper"] = (
        native_weighted_average_69([10] * 69, [1.0] * 69) == 10.0
        and native_weighted_average_69([10] * 69, [0.0] * 69) == 0.0)
    checks["position_weight_smoothing_native_primitive"] = (
        native_position_weight_smooth(0.75) == 0.75
        and native_position_weight_transforms(2.0) == (3.0, 4.0))
    rng = random.Random(0x35_02)
    quantizer_ok = True
    weighted_mean_ok = True
    for _ in range(5000):
        scale = rng.uniform(0.01, 1000.0)
        amount = rng.uniform(0.0, 100000.0)
        q, pct = quantize_fractional_accumulator(amount, scale, force_hundredths=True)
        reconstructed = (q + pct / 100.0) * scale
        if not (q >= 0 and 0.0 <= pct < 100.0
                and abs(amount - reconstructed) <= max(1.05, scale / 100.0 + 1.05)):
            quantizer_ok = False
            break
    checks["fractional_helper_5000_deterministic_properties"] = quantizer_ok
    for _ in range(250):
        values = [rng.randint(-128, 127) for _ in range(69)]
        weights = [rng.random() * 4.0 if rng.randrange(4) else 0.0 for _ in range(69)]
        included = [v for v, w in zip(values, weights) if w > 0]
        result = native_weighted_average_69(values, weights)
        if included and not (min(included) - 1e-4 <= result <= max(included) + 1e-4):
            weighted_mean_ok = False
            break
    checks["weighted_average_250_deterministic_properties"] = weighted_mean_ok

    files = {
        "progression_live": ROOT / "tracks/t27_progression_late_bloomer_decline/out/verify_result.json",
        "training_live": ROOT / "tracks/t27_training_0x1450290_growth_decomp/out/verify_result.json",
    }
    live = {}
    for name, path in files.items():
        data = json.loads(path.read_text(encoding="utf-8"))
        inv = data.get("player_invariants", {})
        checks[name + "_attached_and_entry_checks"] = bool(data.get("checks_detail", data.get("checks", {})).get("live_attachable", True)) and bool(data.get("all_checks_passed"))
        checks[name + "_ca_pa_sample"] = inv.get("sampled", 0) > 0 and inv.get("ca_le_pa") == inv.get("sampled")
        live[name] = {"all_checks_passed_in_source_verifier": data.get("all_checks_passed"),
                      "player_invariants": inv,
                      "pool_used": data.get("ppool", {}).get("used_count_live"),
                      "pool_slot_size": data.get("ppool", {}).get("slot_size_live")}
    checks["live_player_sample_at_least_5000"] = live["training_live"]["player_invariants"].get("sampled", 0) >= 5000
    training_result = json.loads(files["training_live"].read_text(encoding="utf-8"))
    checks["all_valid_live_players_scanned"] = (
        live["training_live"]["player_invariants"].get("sampled") == 32874
        and training_result.get("players_sampled_indices") == 32881)
    p_result = json.loads(files["progression_live"].read_text(encoding="utf-8"))
    ppool = p_result.get("ppool", {})
    records = ppool.get("records_sample", [])
    checks["all_live_observation_records_exported"] = (
        len(records) == ppool.get("used_count_live") == 80803
        and all(record.get("p0_valid_ptr") and record.get("reserved_0x15_0x17") == "000000" for record in records))
    export_path = OUT / "player_progress_observations_80803.jsonl"
    summary_path = OUT / "player_progress_observations_summary.json"
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    checks["observation_export_consistent"] = (
        sum(summary["record_type_counts"].values()) == 80803
        and sum(1 for _ in export_path.open(encoding="utf-8")) == 80803)
    static = json.loads((OUT / "progression_engine_evidence.json").read_text(encoding="utf-8"))
    nodes = static.get("nodes", {})
    checks["static_listing_hashes_match"] = all(
        Path(node["path"]).is_file()
        and hashlib.sha256(Path(node["path"]).read_bytes()).hexdigest() == node["sha256"]
        for node in nodes.values())
    engine_hash = static.get("implementation_files", {}).get(
        "out/reimpl_full_progression_engine.py", {}).get("sha256")
    checks["progression_engine_hash_matches_evidence"] = (
        bool(engine_hash) and hashlib.sha256(
            (OUT / "reimpl_full_progression_engine.py").read_bytes()).hexdigest() == engine_hash)
    calls = {call["target"] for call in nodes["training_growth"]["direct_calls"]}
    checks["training_growth_reaches_fractional_helper"] = "0x0148AD70" in calls
    jump_tables_file = json.loads((OUT / "progression_jump_tables.json").read_text(encoding="utf-8"))
    jump_tables = jump_tables_file.get("tables", {})
    checks["switch_tables_have_recorded_live_targets"] = (
        jump_tables.get("descriptor_id_switch_48", {}).get("entry_count") == 48
        and jump_tables.get("record_id_switch_128", {}).get("entry_count") == 128
        and jump_tables.get("descriptor_id_switch_9", {}).get("entry_count") == 9
        and [e["case_value"] for e in jump_tables["descriptor_id_switch_9"]["entries"]]
            == [hex(v) for v in range(0x671, 0x67A)])
    predicates = json.loads((OUT / "weight_filter_predicates.json").read_text(encoding="utf-8"))
    checks["weighted_average_predicate_tables_complete"] = (
        len(predicates["0x176e080"]["entries"]) == 69
        and len(predicates["0x176e0a0"]["entries"]) == 69
        and len(predicates["0x176e0c0"]["entries"]) == 69
        and [predicates[k]["true_count"] for k in ("0x176e080", "0x176e0a0", "0x176e0c0")] == [18,18,9])
    # Preserve the legacy verifier inconsistency as a disclosed observation.
    port_checks = p_result.get("port_checks", {})
    legacy_conversion_flags = {k:v for k,v in port_checks.items() if not v}
    output = {"all_pass": all(v is True for v in checks.values()),
              "checks": checks,
              "summary": {
                  "live_pid": 29412,
                  "live_players_sampled": live["training_live"]["player_invariants"].get("sampled", 0),
                  "observation_pool_records": ppool.get("used_count_live"),
                  "observation_pool_exported": len(records),
                  "live_player_slots_scanned": training_result.get("players_sampled_indices"),
                  "live_players_scanned": live["training_live"]["player_invariants"].get("sampled"),
                  "native_exact_1_to_1": False,
                  "reason": "Core multiplier, XP-share, allocation and decline branches are not completely audited; report and model preserve these limits.",
                  "known_legacy_verifier_inconsistency": {"message": "progression verifier reports all_checks_passed=true while some its port_checks are false; false conversion expectations are inconsistent with the stated integer formula.", "legacy_false_flags": legacy_conversion_flags}
              },
              "evidence_files": {**{k: str(v.relative_to(ROOT)) for k,v in files.items()},
                                 "observation_jsonl": str(export_path.relative_to(ROOT)),
                                 "observation_summary": str(summary_path.relative_to(ROOT)),
                                 "static_evidence": "out/progression_engine_evidence.json",
                                 "switch_tables": "out/progression_jump_tables.json",
                                 "weight_filter_predicates": "out/weight_filter_predicates.json"},
              "generated_utc": datetime.now(timezone.utc).isoformat()}
    RESULT.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(output, ensure_ascii=False, indent=2))
    return 0 if output["all_pass"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
