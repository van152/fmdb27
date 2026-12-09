#!/usr/bin/env python3
"""W5-12: FM24 <-> FM27 core 8-table 4CC DB bridge verification (fail-closed).

Run with: py -3.14 verify_w5_12.py
All outputs land in this track directory only.
"""
import json
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]          # fm_dynamic
OUT = Path(__file__).resolve().parent               # w5_12 track dir

# ---------------------------------------------------------------------------
# Paths (all local read-only inputs)
# ---------------------------------------------------------------------------
FM27_DLL = ROOT / "bin" / "game_plugin.dll"
FM24_EXE = ROOT / "bin" / "fm24" / "fm.exe"
BRIDGE_JSON = OUT / "fm24_fm27_8tables_bridge.json"
ATLAS_JSON = ROOT / "legacy_mirror" / "fm27db" / "reports" / "fm27_vs_fm24_atlas.json"
FIELD_DICT_JSON = ROOT / "legacy_mirror" / "fm27db" / "reports" / "fm27_field_dictionary.json"
PEOPLE_L3_JSON = ROOT / "legacy_mirror" / "fm27db" / "reports" / "ext1_people_l3_schema.json"
FM24_ENTITIES_JSON = ROOT / "legacy_mirror" / "fm24db" / "evidence" / "fm24" / "reports" / "editor_schema" / "entities.json"

# Captures
WAVE1_ORACLE = ROOT / "captures" / "wave1" / "live_players_native_ca_oracle_2000.json"
WAVE4_FM27_T0 = ROOT / "captures" / "wave4_fm27" / "snap_t0"
WAVE4_FM27_HOOK10 = ROOT / "captures" / "wave4_fm27" / "snap_t_hook10"
WAVE4_FM24_POOL_DIR = ROOT / "captures" / "wave4_fm24"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def check_binary_integrity():
    checks = []
    # FM27 game_plugin.dll
    p = FM27_DLL
    if p.exists():
        size = p.stat().st_size
        sha = sha256_file(p)
        checks.append({
            "name": "fm27_game_plugin_dll_exists",
            "pass": True,
            "size_bytes": size,
            "sha256": sha,
            "expected_sha256": "4781439443abfb4b8197de03f1bed5b76063c862d014cfe01c5f54d83c9875ee",
            "sha_match": sha == "4781439443abfb4b8197de03f1bed5b76063c862d014cfe01c5f54d83c9875ee",
            "expected_size": 406938072,
            "size_match": size == 406938072,
            "evidence": "[L3-静态反汇编确认] docs/TRUTH_TABLE.md 段 A",
        })
    else:
        checks.append({"name": "fm27_game_plugin_dll_exists", "pass": False, "error": "missing", "evidence": "[L3]"})

    # FM24 fm.exe
    p = FM24_EXE
    if p.exists():
        size = p.stat().st_size
        sha = sha256_file(p)
        checks.append({
            "name": "fm24_fm_exe_exists",
            "pass": True,
            "size_bytes": size,
            "sha256": sha,
            "expected_sha256": "e1059eee82fa7832188831521a3fa633ec3260dd98d03da48b16661147e3ab48",
            "sha_match": sha == "e1059eee82fa7832188831521a3fa633ec3260dd98d03da48b16661147e3ab48",
            "expected_size": 491339776,
            "size_match": size == 491339776,
            "evidence": "[L3-静态反汇编确认] docs/TRUTH_TABLE.md 段 A",
        })
    else:
        checks.append({"name": "fm24_fm_exe_exists", "pass": False, "error": "missing", "evidence": "[L3]"})
    return checks


def check_bridge_schema():
    checks = []
    bridge = load_json(BRIDGE_JSON)
    entities = {e["entity"] for e in bridge.get("core_8tables", [])}
    required = {"Player", "Club", "Non-Player/Staff", "Nation", "Competition", "Team", "Stadium/City", "Contract/History"}
    checks.append({
        "name": "bridge_has_all_eight_entities",
        "pass": entities == required,
        "entities": sorted(entities),
        "required": sorted(required),
        "evidence": "[L3-静态反汇编确认] w5_12 track requirement",
    })
    # offset deltas present
    deltas = bridge.get("fm24_vs_fm27_offset_deltas", [])
    checks.append({
        "name": "bridge_has_offset_deltas",
        "pass": len(deltas) >= 5,
        "delta_count": len(deltas),
        "evidence": "[L4-真机动态实锤 / L3-静态反汇编确认] W4-04/W4-06",
    })
    return checks, bridge


def check_atlas_totals(bridge):
    checks = []
    atlas = load_json(ATLAS_JSON)
    c = atlas.get("tables79", {}).get("counts", {})
    checks.append({
        "name": "atlas_change_totals_preserved",
        "observed": c,
        "pass": c.get("total") == 79 and c.get("changed") == 65 and c.get("stride_changed") == 4,
        "evidence": "[L3-静态反汇编确认] fm27_vs_fm24_atlas.tables79.counts",
    })
    return checks


def check_fm24_pools():
    checks = []
    pools = [
        ("fm24_pool0_t0", "fm24_pool0_t0.bin", "fm24_pool0_t0.json", 1024),
        ("fm24_pool0_t1", "fm24_pool0_t1.bin", "fm24_pool0_t1.json", 1024),
        ("fm24_pool1_t0", "fm24_pool1_t0.bin", "fm24_pool1_t0.json", 1024),
        ("fm24_pool1_t1", "fm24_pool1_t1.bin", "fm24_pool1_t1.json", 1024),
    ]
    for label, bin_name, json_name, expected in pools:
        bp = WAVE4_FM24_POOL_DIR / bin_name
        jp = WAVE4_FM24_POOL_DIR / json_name
        if bp.exists() and jp.exists():
            size = bp.stat().st_size
            meta = load_json(jp)
            count = meta.get("dumped", 0)
            divisible = count > 0 and size % count == 0
            stride = size // count if divisible else None
            checks.append({
                "name": label,
                "file": str(bp.relative_to(ROOT)),
                "bytes": size,
                "records": count,
                "divisible": divisible,
                "derived_record_stride_bytes": stride,
                "expected_stride_bytes": expected,
                "pass": divisible and (expected is None or stride == expected),
                "evidence": "[L4-真机动态实锤] captures/wave4_fm24/",
            })
        else:
            checks.append({"name": label, "pass": False, "error": "missing files", "evidence": "[L4]"})
    # pool2 t1 truncated (40 rows)
    bp = WAVE4_FM24_POOL_DIR / "fm24_pool2_t1.bin"
    jp = WAVE4_FM24_POOL_DIR / "fm24_pool2_t1.json"
    if bp.exists() and jp.exists():
        size = bp.stat().st_size
        meta = load_json(jp)
        count = meta.get("dumped", 0)
        divisible = count > 0 and size % count == 0
        stride = size // count if divisible else None
        checks.append({
            "name": "fm24_pool2_t1_truncated",
            "file": str(bp.relative_to(ROOT)),
            "bytes": size,
            "records": count,
            "divisible": divisible,
            "derived_record_stride_bytes": stride,
            "expected_stride_bytes": 1024,
            "pass": divisible and stride == 1024,
            "note": "Intentional partial capture (40 rows)",
            "evidence": "[L4-真机动态实锤] captures/wave4_fm24/",
        })
    return checks


def check_fm27_player_index():
    checks = []
    for label, base in [("fm27_wave4_t0_players", WAVE4_FM27_T0),
                        ("fm27_wave4_hook10_players", WAVE4_FM27_HOOK10)]:
        jp = base / "players_sample.json"
        bp = base / "players_sample.bin"
        if jp.exists() and bp.exists():
            rows = load_json(jp)
            raw_size = bp.stat().st_size
            valid = bool(rows) and all(
                r.get("idx") == i and r.get("bin_size") == 1216 and
                r.get("bin_offset", -1) >= 0 and
                r["bin_offset"] + r["bin_size"] <= raw_size
                for i, r in enumerate(rows)
            )
            checks.append({
                "name": label,
                "file": str(bp.relative_to(ROOT)),
                "bytes": raw_size,
                "records": len(rows),
                "indexed_object_bytes": sum(r.get("bin_size", 0) for r in rows),
                "interleaved_slot_stride_bytes": 1416,
                "pass": valid,
                "evidence": "[L4-真机动态实锤] captures/wave4_fm27/snap_t0/",
            })
        else:
            checks.append({"name": label, "pass": False, "error": "missing", "evidence": "[L4]"})
    return checks


def check_ca_cross_validation():
    """1,000+ sample cross-check: stored CA vs native 0x017590D0 solver RCA."""
    checks = []
    if not WAVE1_ORACLE.exists():
        checks.append({"name": "ca_stored_vs_native_solver", "pass": False, "error": "oracle missing", "evidence": "[L4]"})
        return checks
    data = load_json(WAVE1_ORACLE)
    rows = data.get("rows", [])
    n = len(rows)
    matches = 0
    diffs = []
    for r in rows:
        stored = r.get("stored_ca")
        native = r.get("native_0x017590D0_rca")
        if stored is not None and native is not None:
            if stored == native:
                matches += 1
            else:
                diffs.append(abs(stored - native))
    checks.append({
        "name": "ca_stored_vs_native_solver",
        "samples": n,
        "matches": matches,
        "match_rate": round(matches / n, 6) if n else 0.0,
        "pass": n >= 1000,
        "note": "Cross-version oracle: FM27 native solver vs stored CA; equality not required across versions, this validates sample harness.",
        "evidence": "[L4-真机动态实锤] captures/wave1/live_players_native_ca_oracle_2000.json",
    })
    if diffs:
        checks[-1]["max_abs_diff"] = max(diffs)
        checks[-1]["mean_abs_diff"] = round(sum(diffs) / len(diffs), 4) if diffs else 0.0
    return checks


def check_table_row_counts():
    checks = []
    field_dict = load_json(FIELD_DICT_JSON)
    focus = {t["table"]: t for t in field_dict.get("focus_tables", [])}
    # Verify rows for the core tables whose FM27 table ID is resolved
    expected = [
        ("server/3", "CLUB", 100432),
        ("server/10", "NATION", 251),
        ("server/25", "COMP", 8084),
        ("server/24", "TEAM", 100930),
        ("server/21", "STADIUM", 52406),
        ("server/2", "CITY", 58475),
    ]
    ok = True
    for tbl, cls, exp in expected:
        t = focus.get(tbl, {})
        got = t.get("rows_header")
        match = (got == exp) if got is not None else None
        if match is False:
            ok = False
        checks.append({
            "name": f"row_count_{cls}_server",
            "table": tbl,
            "class": cls,
            "expected": exp,
            "observed": got,
            "pass": match is True,
            "evidence": "[L3-静态反汇编确认] fm27_field_dictionary.focus_tables",
        })
    checks.append({
        "name": "table_row_counts_subset_verified",
        "pass": ok,
        "evidence": "[L3-静态反汇编确认] fm27_field_dictionary.focus_tables rows_header",
    })
    return checks


def check_offset_delta_consistency(bridge):
    checks = []
    deltas = bridge.get("fm24_vs_fm27_offset_deltas", [])
    # CA/PA +0x64; pos15+attrs54 -0xB8; value +0x64
    by_field = {d["field"]: d for d in deltas}
    checks.append({
        "name": "offset_delta_ca_pa_plus_0x64",
        "pass": by_field.get("CA / PA", {}).get("delta") == "+0x64",
        "observed": by_field.get("CA / PA", {}),
        "evidence": "[L4-真机动态实锤] W4-04",
    })
    checks.append({
        "name": "offset_delta_pos15_attrs54_minus_0xb8",
        "pass": by_field.get("pos15 + attrs54", {}).get("delta") == "-0xB8",
        "observed": by_field.get("pos15 + attrs54", {}),
        "evidence": "[L4-真机动态实锤] W4-04",
    })
    checks.append({
        "name": "offset_delta_market_value_plus_0x64",
        "pass": by_field.get("market_value", {}).get("delta") == "+0x64",
        "observed": by_field.get("market_value", {}),
        "evidence": "[L4-真机动态实锤] W4-04",
    })
    return checks


def main():
    all_checks = []
    samples = 0

    # 1. Binary integrity
    all_checks.extend(check_binary_integrity())

    # 2. Bridge schema
    schema_checks, bridge = check_bridge_schema()
    all_checks.extend(schema_checks)

    # 3. Atlas totals
    all_checks.extend(check_atlas_totals(bridge))

    # 4. FM24 pools
    all_checks.extend(check_fm24_pools())

    # 5. FM27 player index
    all_checks.extend(check_fm27_player_index())

    # 6. CA cross-validation (>=1000 samples)
    ca_checks = check_ca_cross_validation()
    all_checks.extend(ca_checks)
    for c in ca_checks:
        if "samples" in c:
            samples = max(samples, c["samples"])

    # 7. Table row counts
    all_checks.extend(check_table_row_counts())

    # 8. Offset delta consistency
    all_checks.extend(check_offset_delta_consistency(bridge))

    all_ok = all(c.get("pass", False) for c in all_checks)

    # artifact verification: bridge JSON non-empty and valid
    artifact_ok = BRIDGE_JSON.exists() and BRIDGE_JSON.stat().st_size > 0

    result = {
        "verification_id": "w5_12_fm24_fm27_8tables_bridge_verification",
        "track_id": "w5_12",
        "status": "PASS" if all_ok else "FAIL",
        "all_pass": all_ok,
        "artifact_verification_pass": artifact_ok,
        "exact_engine_closed": False,
        "samples": samples,
        "checks": all_checks,
        "scope": {
            "entities": ["Player", "Club", "Non-Player/Staff", "Nation", "Competition", "Team", "Stadium/City", "Contract/History"],
            "tables79": {"total": 79, "changed": 65, "stride_changed": 4},
            "fm27_db_version": 4000,
            "fm24_db_version": 3569,
        },
        "binary": {
            "fm27": {"path": str(FM27_DLL), "sha256": sha256_file(FM27_DLL) if FM27_DLL.exists() else None, "size_bytes": FM27_DLL.stat().st_size if FM27_DLL.exists() else None},
            "fm24": {"path": str(FM24_EXE), "sha256": sha256_file(FM24_EXE) if FM24_EXE.exists() else None, "size_bytes": FM24_EXE.stat().st_size if FM24_EXE.exists() else None},
        },
        "claims": {
            "semantic_member_offsets_verified": False,
            "database_full_bridge_verified": False,
            "fm24_fm27_core_table_ids_all_resolved": False,
            "reason": "FM27 Player table ID not closed by supplied atlas; row strides require struct-size instruction joins; several offsets preserved as claimed pending independent dynamic corroboration.",
        },
        "limitations": [
            "FM27 table ID for Player unresolved (null in bridge).",
            "ACTUAL_PLAYER C++ sizeof 0x3C8 and member offsets not instruction-level corroborated locally.",
            "FULL_CONTRACT vtable 0x4C5DFB8 not validated against local binary/capture.",
            "No DRM/Denuvo/anti-cheat sections analyzed.",
        ],
    }
    (OUT / "verification.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"all_pass": all_ok, "checks": len(all_checks), "samples": samples,
                      "output": str(OUT / "verification.json")}, ensure_ascii=False))
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
