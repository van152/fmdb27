#!/usr/bin/env python3
"""Verify the bundled progression implementation against prior read-only PID evidence.

Intentionally does not attach to fm.exe, inspect process memory, or rescan players.
The user requested stopping further scanning; --pid identifies the already captured
PID snapshot and is checked against its recorded PID. `all_pass` is artifact/evidence
integrity only, not a claim of 1:1 engine recovery.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
from datetime import datetime, timezone

OUT = Path(__file__).resolve().parent


def load(name: str):
    return json.loads((OUT / name).read_text(encoding="utf-8"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pid", type=int, default=29412,
                    help="check the existing captured PID evidence; no process attach occurs")
    args = ap.parse_args()

    snapshot = load("live_pid_29412_snapshot.json")
    catalog = load("progression_engine_catalog.json")
    evidence = load("progression_engine_evidence.json")
    jump_tables = load("progression_jump_tables.json")["tables"]
    predicates = load("weight_filter_predicates.json")
    checks: dict[str, bool] = {}

    checks["requested_pid_matches_prior_live_snapshot"] = args.pid == snapshot["pid"] == 29412
    checks["prior_live_attach_and_build_evidence"] = (
        snapshot["live_attachable"] is True
        and snapshot["process"] == "fm.exe"
        and snapshot["build"] == "FM27 Steam build 26797085")
    ps = snapshot["player_scan"]
    checks["prior_live_player_invariants"] = (
        ps["slots_scanned"] == 32881
        and ps["valid_players"] == ps["ca_le_pa"] == ps["pa_positive"] == 32874)
    pool = snapshot["observation_pool"]
    export = OUT / pool["export_path"]
    checks["prior_live_observation_export_complete"] = (
        pool["used_records"] == pool["records_exported"] == 80803
        and pool["record_size"] == 24
        and export.is_file()
        and sum(1 for _ in export.open(encoding="utf-8")) == 80803)

    nodes = evidence.get("nodes", {})
    listing_hashes_ok = bool(nodes)
    for node in nodes.values():
        local = OUT / Path(node["path"]).name
        if not local.is_file() or hashlib.sha256(local.read_bytes()).hexdigest() != node["sha256"]:
            listing_hashes_ok = False
            break
    checks["bundled_static_listing_hashes_match"] = listing_hashes_ok
    engine_hash = evidence.get("implementation_files", {}).get(
        "out/reimpl_full_progression_engine.py", {}).get("sha256")
    engine = OUT / "reimpl_full_progression_engine.py"
    checks["engine_source_hash_matches_evidence"] = (
        bool(engine_hash) and engine.is_file()
        and hashlib.sha256(engine.read_bytes()).hexdigest() == engine_hash)
    checks["switch_tables_have_expected_live_entries"] = (
        jump_tables.get("descriptor_id_switch_48", {}).get("entry_count") == 48
        and jump_tables.get("record_id_switch_128", {}).get("entry_count") == 128
        and jump_tables.get("descriptor_id_switch_9", {}).get("entry_count") == 9
        and len(jump_tables["descriptor_id_switch_9"]["entries"]) == 9)
    checks["weight_filter_predicate_tables_complete"] = (
        [len(predicates[k]["entries"]) for k in ("0x176e080", "0x176e0a0", "0x176e0c0")] == [69,69,69]
        and [predicates[k]["true_count"] for k in ("0x176e080", "0x176e0a0", "0x176e0c0")] == [18,18,9])
    required = ["REPORT.md", "DONE.md", "reimpl_full_progression_engine.py",
                "progression_engine_catalog.json", "progression_engine_evidence.json"]
    checks["required_deliverables_present"] = all((OUT / name).is_file() for name in required)
    checks["limitations_explicitly_preserved"] = (
        catalog["status"] == "partial_reference_model; not a complete 1:1 engine"
        and len(catalog["unresolved"]) >= 5)

    result = {
        "all_pass": all(checks.values()),
        "checks": checks,
        "summary": {
            "pid_evidence": snapshot["pid"],
            "live_validation_mode": "prior read-only PID snapshot; no new attach or player scan",
            "valid_players_in_prior_scan": ps["valid_players"],
            "observation_records_in_prior_export": pool["records_exported"],
            "native_exact_1_to_1": False,
            "note": "all_pass certifies the bundled implementation/evidence and prior live snapshot integrity; unresolved core behavior is not represented as recovered."
        },
        "generated_utc": datetime.now(timezone.utc).isoformat()
    }
    (OUT / "verify_result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["all_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
