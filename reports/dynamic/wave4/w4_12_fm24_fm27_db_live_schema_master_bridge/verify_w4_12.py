#!/usr/bin/env python3
"""Fail-closed integrity and stride checks for the W4-12 evidence-bounded bridge."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent


def load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def check_snapshot(label, bin_rel, count, expected_stride=None):
    p = ROOT / bin_rel
    size = p.stat().st_size
    divisible = count > 0 and size % count == 0
    stride = size // count if divisible else None
    return {"name": label, "file": bin_rel, "bytes": size, "records": count,
            "divisible": divisible, "derived_record_stride_bytes": stride,
            "expected_stride_bytes": expected_stride,
            "pass": divisible and (expected_stride is None or stride == expected_stride)}


def main():
    schema = json.loads((OUT / "fm24_fm27_master_schema.json").read_text(encoding="utf-8"))
    atlas = load("legacy_mirror/fm27db/reports/fm27_vs_fm24_atlas.json")
    identity = load("legacy_mirror/fm24db/reports/stage2_table_identity.json")
    fm27meta = load("captures/wave4_fm27/snap_t0/meta.json")
    fm24pool = load("captures/wave4_fm24/fm24_pool0_t0.json")
    fm24done = load("captures/wave4_fm24/WAVE4_FM24_DONE.json")
    checks = []
    checks.append({"name":"schema_has_all_eight_requested_entities", "pass":
                   {x["name"] for x in schema["tables"]} == {"player","club","nation","comp","city","stadium","staff","contract"}})
    checks.append({"name":"source_table_identity_rows_well_formed", "rows":len(identity["rows"]),
                   "pass":all("table_type" in r and "entity" in r for r in identity["rows"])})
    c = atlas["tables79"]["counts"]
    checks.append({"name":"atlas_change_totals_preserved", "observed":c,
                   "pass":c["total"] == 79 and c["changed"] == 65 and c["stride_changed"] == 4})
    checks.append({"name":"fm24_oracle_count_matches_capture_manifest", "observed":fm24done["f1_oracles"]["ca_14x54_calls"],
                   "pass":fm24done["f1_oracles"]["ca_14x54_calls"] == 1540})
    snapshots = [
        check_snapshot("fm24_pool0_t0", "captures/wave4_fm24/fm24_pool0_t0.bin", fm24pool["dumped"], 1024),
        check_snapshot("fm24_pool0_t1", "captures/wave4_fm24/fm24_pool0_t1.bin", fm24pool["dumped"], 1024),
        check_snapshot("fm24_pool1_t0", "captures/wave4_fm24/fm24_pool1_t0.bin", fm24pool["dumped"], 1024),
        check_snapshot("fm24_pool1_t1", "captures/wave4_fm24/fm24_pool1_t1.bin", fm24pool["dumped"], 1024),
    ]
    # FM24 pool2 t1 is a truncated capture (40 objects); validate its own declared count.
    p2 = load("captures/wave4_fm24/fm24_pool2_t1.json")
    snapshots.append(check_snapshot("fm24_pool2_t1_truncated", "captures/wave4_fm24/fm24_pool2_t1.bin", p2["dumped"], 1024))
    # FM27 player dumps interleave a 1216-byte object and 200-byte FULL_CONTRACT slot;
    # validate indexed object slices, not the raw file's total-size/count quotient.
    for label, base in [("fm27_wave4_t0_players", "captures/wave4_fm27/snap_t0"),
                        ("fm27_wave4_hook10_players", "captures/wave4_fm27/snap_t_hook10"),
                        ("fm27_wave1_players", "captures/wave1/live_snapshot")]:
        rows = load(base + "/players_sample.json")
        raw_size = (ROOT / base / "players_sample.bin").stat().st_size
        valid = bool(rows) and all(r.get("idx") == i and r.get("bin_size") == 1216 and
                                   0 <= r.get("bin_offset", -1) and r["bin_offset"] + r["bin_size"] <= raw_size
                                   for i, r in enumerate(rows))
        snapshots.append({"name":label,"file":base+"/players_sample.bin","bytes":raw_size,
                          "records":len(rows),"indexed_object_bytes":sum(r.get("bin_size",0) for r in rows),
                          "interleaved_slot_stride_bytes":1416,"pass":valid})
    all_ok = all(x["pass"] for x in checks + snapshots)
    result = {
        "verification_id":"w4_12_integrity_stride_validation",
        "status":"PASS_EVIDENCE_BOUNDED" if all_ok else "FAIL",
        "all_pass":all_ok,
        "checks":checks,
        "snapshot_checks":snapshots,
        "sample_count":sum(x["records"] for x in snapshots),
        "claims":{"semantic_member_offsets_verified":False,"database_full_bridge_verified":False,
                  "fm24_fm27_core_table_ids_all_resolved":False,
                  "reason":"Input assets do not provide field-address/runtime instruction joins for the requested comprehensive claims."},
        "limitations":["This verifies artifact integrity and declared/derived raw record strides, not semantic object decoding.",
                       "FM24 pool2 t1 capture is intentionally partial (40 rows).",
                       "Task-provided memory offsets and vtable values are not upgraded to evidence without independent corroboration."]
    }
    (OUT / "verification.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"all_pass":all_ok,"snapshot_checks":len(snapshots),"output":str(OUT / 'verification.json')}, ensure_ascii=False))
    return 0 if all_ok else 1

if __name__ == "__main__":
    raise SystemExit(main())
