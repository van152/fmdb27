#!/usr/bin/env python3
"""Generate a machine + human manifest for the fm_dynamic repo.

Scans every track directory under wave1..wave4, measures deliverables
(REPORT.md / verification.json / code), extracts the pass status recorded in
verification.json, and writes:

    docs/manifest.json     machine-readable inventory
    docs/TRACK_INDEX.md    human-readable index table (generated, do not hand-edit)

Also prints a short health summary (missing reports / missing verification).

Usage:
    python scripts/repo_manifest.py            # write files + print summary
    python scripts/repo_manifest.py --check    # exit 1 if any track is incomplete
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WAVES = ["wave1", "wave2", "wave3", "wave4", "wave5"]

# Model assigned to each track. Source: SUMMARY_WAVE1_TO_3.md and
# SUMMARY_WAVE4_FM27_FM24.md acceptance tables. Manual mapping on purpose:
# prompts do not record the model, and log filenames are inconsistent.
MODELS = {
    "w1_01_canonical_audit_cleanup": "gpt-6-luna:high@CH-B",
    "w1_02_reimpl_5000_backtest": "gpt-6-luna:high@CH-B",
    "w1_03_valuation_0x1605d50_closure": "gpt-6-luna:high@CH-B",
    "w1_04_role_registry_fix": "gpt-6-luna:high@CH-B",
    "w1_05_contract_agent_closure": "hy4flash-free@CH-E",
    "w1_06_star_rating_scouting_closure": "gpt-6.2-astra:high@CH-A",
    "w1_07_ppm_64_consumers": "gpt-6-luna:high@CH-B",
    "w1_08_medical_roi_closure": "gpt-6-luna:high@CH-B",
    "w1_09_consistency_weakfoot_closure": "gpt-6-luna:high@CH-B",
    "w1_10_db_live_schema_unification": "gpt-6-luna:high@CH-B",
    "w2_d1_multiday_diff_growth_retraining": "muse-ember-1.1-free@CH-D",
    "w2_d2_match_engine_hotpaths_rip_bp": "nemotron-3.5-super-vl:xhigh@CH-C",
    "w2_d3_valuation_truth_and_bp_closure": "gpt-6-luna:high@CH-B",
    "w2_d4_native_14x54_ca_matrix_closure": "gpt-6.2-astra:high@CH-A",
    "w3_a1_var_offside_penalty_stoppage": "gpt-6.2-astra:high@CH-A",
    "w3_a2_oi_ai_counter_tactics": "gpt-6.2-astra:high@CH-A",
    "w3_a3_match_duels_gk_setpieces": "gpt-6.2-astra:high@CH-A",
    "w3_a4_teamtalk_press_dynamics_promises": "gpt-6.2-astra:high@CH-A",
    "w3_a5_momentum_prng_referee_qme_truth": "gpt-6.2-astra:high@CH-A",
    "w3_a6_finance_ffp_dynamic_rep_46day": "gpt-6.2-astra:high@CH-A",
    "w4_01_fm27_valuation_0x234_halfseason_closure": "gpt-6.2-astra:high@CH-A",
    "w4_02_fm27_winter_transfer_ai_contracts": "gpt-6.2-astra:high@CH-A",
    "w4_03_fm27_newgen_youth_intake_engine": "gpt-6.2-astra:high@CH-A",
    "w4_04_fm24_live_ca_valuation_struct_vs_fm27": "gpt-6.2-astra:high@CH-A",
    "w4_05_fm24_match_engine_oi_momentum_vs_fm27": "gpt-6.2-astra:high@CH-A",
    "w4_06_fm24_transfer_contract_scouting_training_vs_fm27": "gpt-6.2-astra:high@CH-A",
    "w4_07_fm27_halfseason_lifecycle_growth_decline": "muse-ember-1.1-free@CH-D",
    "w4_08_fm27_me_kinematics_tactics_roles_deep": "deepseek-v4.1-flash:max@CH-E",
    "w4_09_fm27_manager_ai_board_intl_awards": "gpt-6.2-astra:high@CH-A (rescue; first pass minimax-m3.1-flash@CH-C)",
    "w4_10_fm27_training_condition_sharpness_jadedness": "hy4flash-free:high@CH-E",
    "w4_11_w3_a1_a6_closure_and_audit": "gpt-6-luna:high@CH-B",
    "w4_12_fm24_fm27_db_live_schema_master_bridge": "gpt-6-luna:high@CH-B",
    "w4_13_fm27_competition_rules_reputation_coefficients": "gpt-6-luna:high@CH-B",
    "w4_14_fm_unified_sdk_and_truth_registry": "gpt-6-luna:high@CH-B",
    "w5_01_fm27_var_offside_penalty_stoppage": "gpt-6.2-astra:xhigh@CH-A",
    "w5_02_fm27_me_tactics_roles_true_bridge": "gpt-6.2-astra:xhigh@CH-A",
    "w5_03_fm27_me_shooting_xg_gk_duels": "gpt-6.2-astra:xhigh@CH-A",
    "w5_04_fm27_competition_euro_coeff_workpermit": "gpt-6.2-astra:xhigh@CH-A",
    "w5_05_fm27_training_attr_mapping_coach_stars": "gpt-6.2-sol:xhigh@CH-A",
    "w5_06_fm27_injuries_fatigue_stamina_recovery": "gpt-6.2-sol:xhigh@CH-A",
    "w5_07_fm27_ppm_64_me_consumers": "gpt-6.2-astra:xhigh@CH-A (rescue)",
    "w5_08_fm27_teamtalk_promises_morale_cohesion": "gpt-6.2-astra:xhigh@CH-A (rescue)",
    "w5_09_fm27_transfer_negotiation_ai_ffp": "gpt-6.2-astra:xhigh@CH-A (rescue)",
    "w5_10_fm24_vs_fm27_me_shooting_gk_tactics_diff": "gpt-6.2-sol:xhigh@CH-A (rescue)",
    "w5_11_fm24_vs_fm27_valuation_newgen_injuries_diff": "gpt-6.2-astra:xhigh@CH-A (rescue)",
    "w5_12_fm24_fm27_db_8tables_4cc_master_bridge": "nemotron-3.5-super-vl-120b-a12b:xhigh@CH-C",
    "w5_13_fm27_fm24_rtti_vtable_me_hotpath_atlas": "nemotron-3.5-super-vl-120b-a12b:xhigh@CH-C",
    "w5_14_fm27_live_snapshots_deep_anomalies_and_aging": "muse-ember-1.1-free@CH-D",
    "w5_15_fm27_clubs_staff_binary_archaeology": "muse-ember-1.1-free@CH-D",
    "w5_16_fm24_fm27_prng_constants_and_strings_diff": "nemotron-3.5-super-vl-120b-a12b:xhigh@CH-C",
    "w5_17_fm27_womens_football_and_match_ai_subs": "gpt-6.2-astra:xhigh@CH-A",
    "w5_18_fm27_valuation_0x166e970_static_and_3snap_closure": "muse-ember-1.1-free@CH-D",
    "w5_19_fm27_match_rating_and_player_form_engine": "gpt-6.2-sol:xhigh@CH-A",
    "w5_20_fm27_media_press_social_and_manager_reputation": "gpt-6.2-sol:xhigh@CH-A",
    "w5_21_fm27_fm24_db_enums_and_constants_catalog": "gpt-6.2-sol:xhigh@CH-A (rescue)",
    "w5_22_fm27_me_gk_saves_passing_dribbling_fouls": "gpt-6.2-astra:xhigh@CH-A",
    "w5_23_fm27_fm24_scouting_knowledge_and_recruitment_ai": "gpt-6.2-astra:xhigh@CH-A",
    "w5_24_fm27_fm24_setpiece_routines_and_corners_freekicks_deep": "gpt-6.2-astra:xhigh@CH-A",
    "w5_25_fm27_valuation_helpers_deep_closure": "muse-ember-1.1-free@CH-D",
    "w5_26_fm27_fm24_international_callups_fifa_ranking_tournaments": "gpt-6.2-astra:xhigh@CH-A",
    "w5_27_fm27_fm24_qme_background_sim_and_league_table_engine": "gpt-6.2-sol:xhigh@CH-A",
    "w5_28_fm27_fm24_loan_and_affiliate_club_ai_engine": "gpt-6.2-sol:xhigh@CH-A",
    "w5_29_fm27_fm24_stadium_attendance_tickets_and_weather_tables": "nemotron-3.5-super-vl-120b-a12b:xhigh@CH-C",
    "w5_30_fm24_valuation_engine_static_closure_vs_fm27": "muse-ember-1.1-free@CH-D",
    "w5_31_fm27_fm24_mentoring_dynamics_personality_evolution": "gpt-6.2-astra:xhigh@CH-A",
    "w5_32_fm27_fm24_ai_squad_selection_rotation_and_playing_time": "gpt-6.2-sol:xhigh@CH-A",
    "w5_33_fm27_fm24_editor_data_fmf_and_save_compression_schema": "nemotron-3.5-super-vl-120b-a12b:xhigh@CH-C",
}

PASS_KEYS = ("all_pass", "passed", "overall_pass", "status")


def count_lines(path: Path) -> int:
    try:
        with path.open("rb") as fh:
            return sum(1 for _ in fh)
    except OSError:
        return 0


def dir_size(path: Path) -> int:
    total = 0
    for base, _dirs, files in os.walk(path):
        for name in files:
            try:
                total += os.path.getsize(os.path.join(base, name))
            except OSError:
                pass
    return total


def read_verification(path: Path) -> dict:
    """Pull the pass-ish keys out of verification.json without assuming a schema."""
    info: dict = {"exists": path.exists(), "size": 0, "status": None, "parse_error": None}
    if not path.exists():
        return info
    info["size"] = path.stat().st_size
    try:
        data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
    except Exception as exc:  # noqa: BLE001 - report, do not crash the manifest
        info["parse_error"] = str(exc)[:160]
        return info
    if isinstance(data, dict):
        for key in PASS_KEYS:
            if key in data:
                value = data[key]
                if isinstance(value, (str, int, float, bool)) or value is None:
                    info[key] = value
                else:
                    info[key] = f"<{type(value).__name__}>"
    else:
        info["status"] = f"<{type(data).__name__}>"
    return info


def scan_track(wave: str, track_dir: Path) -> dict:
    files = sorted(p for p in track_dir.iterdir() if p.is_file())
    names = {p.name for p in files}
    # recursive: w4_14 keeps its SDK under fm_truth_sdk/
    py_files = [
        p for p in track_dir.rglob("*.py") if "__pycache__" not in p.parts
    ]
    rep = track_dir / "REPORT.md"
    ver = track_dir / "verification.json"

    big = [
        {"name": p.name, "bytes": p.stat().st_size}
        for p in files
        if p.stat().st_size >= 512 * 1024
    ]

    missing = []
    if not rep.exists() or rep.stat().st_size < 100:
        missing.append("REPORT.md")
    if not ver.exists() or ver.stat().st_size == 0:
        missing.append("verification.json")

    return {
        "id": track_dir.name,
        "wave": wave,
        "model": MODELS.get(track_dir.name, "unknown"),
        "report_bytes": rep.stat().st_size if rep.exists() else 0,
        "py_files": len(py_files),
        "py_lines": sum(count_lines(p) for p in py_files),
        "verify_scripts": sorted(n for n in names if n.startswith("verify_") and n.endswith(".py")),
        "verification": read_verification(ver),
        "large_files": big,
        "missing": missing,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="exit non-zero when a track is incomplete")
    args = ap.parse_args()

    tracks = []
    for wave in WAVES:
        wave_dir = ROOT / wave
        if not wave_dir.is_dir():
            continue
        for track_dir in sorted(p for p in wave_dir.iterdir() if p.is_dir()):
            if track_dir.name == "__pycache__":
                continue
            tracks.append(scan_track(wave, track_dir))

    totals = {
        "tracks": len(tracks),
        "report_bytes": sum(t["report_bytes"] for t in tracks),
        "py_files": sum(t["py_files"] for t in tracks),
        "py_lines": sum(t["py_lines"] for t in tracks),
        "incomplete_tracks": [t["id"] for t in tracks if t["missing"]],
    }

    dirs = {}
    for name in ("bin", "captures", "legacy_mirror", "logs", "prompts", "sessions", "scripts", "docs") + tuple(WAVES):
        p = ROOT / name
        if p.is_dir():
            dirs[name] = {"bytes": dir_size(p), "files": sum(len(fs) for _, _, fs in os.walk(p))}

    manifest = {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "root": str(ROOT),
        "waves": WAVES,
        "totals": totals,
        "top_level_dirs": dirs,
        "tracks": tracks,
    }

    docs = ROOT / "docs"
    if args.check:
        # read-only mode: never rewrite the index, just report gaps
        print(f"tracks={len(tracks)}  reports={totals['report_bytes'] / 1024:.1f} KB  "
              f"py={totals['py_files']} files / {totals['py_lines']} lines")
        if totals["incomplete_tracks"]:
            print("incomplete: " + ", ".join(totals["incomplete_tracks"]))
            return 1
        print("all tracks complete")
        return 0

    docs.mkdir(exist_ok=True)
    (docs / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    # ---- human index -------------------------------------------------------
    lines = [
        "# 轨道索引（自动生成）",
        "",
        "> 本文件由 `scripts/repo_manifest.py` 生成，请勿手工编辑。",
        f"> 生成时间：{manifest['generated_at']}",
        "",
        f"- 轨道总数：**{totals['tracks']}**（Wave 1–4）",
        f"- 报告总量：**{totals['report_bytes'] / 1024:.1f} KB**",
        f"- 代码规模：**{totals['py_files']} 个 .py / {totals['py_lines']:,} 行**",
        f"- 交付不完整：**{len(totals['incomplete_tracks'])} 轨**"
        + (f"（{', '.join(totals['incomplete_tracks'])}）" if totals["incomplete_tracks"] else ""),
        "",
    ]
    for wave in WAVES:
        group = [t for t in tracks if t["wave"] == wave]
        if not group:
            continue
        lines += [
            f"## {wave}（{len(group)} 轨）",
            "",
            "| 轨道 | 模型 | 报告 | 代码 | 验证结论 | 缺失 |",
            "|---|---|---:|---:|---|---|",
        ]
        for t in group:
            v = t["verification"]
            if not v["exists"]:
                verdict = "无 verification.json"
            elif v.get("status"):
                verdict = str(v["status"])
            elif v.get("artifact_verification_pass") is True and v.get("exact_engine_closed") is False:
                verdict = "产物校验 PASS / 引擎未闭合"
            elif v.get("all_pass") is True:
                verdict = "PASS"
            elif v.get("all_pass") is False:
                verdict = "fail-closed"
            elif v.get("overall_pass") is True:
                verdict = f"{v.get('passed', '?')} 项全过"
            elif v.get("passed") is True:
                verdict = "PASS"
            elif v.get("passed") is not None:
                verdict = f"passed={v['passed']}"
            else:
                verdict = "已落盘（无统一字段）"
            verdict = verdict.replace("|", "/")[:56]
            lines.append(
                f"| `{t['id']}` | `{t['model']}` | {t['report_bytes'] / 1024:.1f} KB | "
                f"{t['py_lines']} 行 | {verdict} | {', '.join(t['missing']) or '—'} |"
            )
        lines.append("")

    (docs / "TRACK_INDEX.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # ---- console summary ---------------------------------------------------
    print(f"tracks={totals['tracks']}  reports={totals['report_bytes'] / 1024:.1f} KB  "
          f"py={totals['py_files']} files / {totals['py_lines']} lines")
    for name, info in dirs.items():
        print(f"  {name:14} {info['bytes'] / 1024 / 1024:8.1f} MB  {info['files']:5d} files")
    if totals["incomplete_tracks"]:
        print("incomplete: " + ", ".join(totals["incomplete_tracks"]))
    print("wrote docs/manifest.json and docs/TRACK_INDEX.md")

    if args.check and totals["incomplete_tracks"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
