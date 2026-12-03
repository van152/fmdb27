#!/usr/bin/env python3
"""Stage a matched-TAC scaffold for the FM27 match-meta attribute probe.

The TAC input is copied read-only from the official simatch.fmf and roundtrip
verified. Editor Data team XML/FMF generation fails closed: available tools do
not establish standard update XML or accepted user-FMF output.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import sys

import fm27_config as cfg

GAME_LIB = cfg.ROOT / "tools" / "game_engine" / "lib"
sys.path.insert(0, str(GAME_LIB))
import afe_codec  # noqa: E402
import tac_codec  # noqa: E402
import tac_semantic  # noqa: E402

OUT = cfg.SCRATCH_DIR / "w10_overnight_autonomy" / "a1_probe_factory_fmf" / "out"
SOURCE_FMF = cfg.GAME_DIR / "shared" / "data" / "simatch.fmf"
TACTIC_PREFIX = "simatch/tactics/gegenpress/1--4-3-3 DM Wide _ 4-3-3 DM Wide - gegenpress.tac"
ATTRIBUTES = ("Pace", "Acceleration", "Jumping", "Finishing", "Passing")
METRICS = (
    "minutes", "score_for", "score_against", "shots", "shots_on_target", "xg",
    "passes_attempted", "passes_completed", "pass_completion_pct", "key_passes",
    "crosses_attempted", "crosses_completed", "duels_aerial_won", "headers",
    "sprints", "distance_km", "accelerations", "player_rating", "injuries",
)


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def safe_write(path: Path, raw: bytes) -> None:
    root = OUT.resolve()
    target = path.resolve()
    if not target.is_relative_to(root) or target == root:
        raise ValueError(f"write outside task output denied: {target}")
    if target.exists() and (not target.is_file() or target.stat().st_nlink != 1):
        raise ValueError(f"unsafe existing output: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(raw)


def make_framework(source: str, source_hash: str) -> dict:
    arms = [{"arm": "baseline", "changed_attribute": None, "attribute_value": None}]
    arms.extend({"arm": f"{name.lower()}_max", "changed_attribute": name,
                 "attribute_value": 20} for name in ATTRIBUTES)
    return {
        "task": "probe C: match-meta player attributes with matched IP/OOP tactic",
        "status": "tactic_reference_staged_team_editor_data_held",
        "tactic_control": {"archive_member": source, "sha256": source_hash,
                           "meaning": "same official TAC bytes copied into every arm; no tactical setting varied"},
        "planned_arms": arms,
        "team_editor_data": "not generated; standard Editor Data update XML and FM27 user-FMF roundtrip remain unclosed",
        "design": {
            "team_pairing": "identical roster, roles, training, morale, condition, familiarity and tactics; only the named attribute may differ",
            "attribute_scale": "20 is requested maximum; verify the actual FM27 scale and confirm in decoded post-match player snapshot before treating as applied",
            "tactic": "identical 4-3-3 DM Wide IP / OOP Gegenpress reference in all arms; keep the same .tac hash",
            "replication": "run paired fixtures with sides swapped and multiple fixed-seed/repeat runs; record build, date, match engine and save state",
            "confounds": ["opponent", "home advantage", "weather", "fatigue", "morale", "injuries", "roles/duties", "tactical familiarity", "random match seed"],
        },
        "post_match_metrics": list(METRICS),
        "analysis": {
            "primary": "per-arm minus baseline mean and median, with sample count and standard deviation for each metric",
            "paired": "compute per-fixture difference within matched seed/opponent/venue, then summarize paired differences",
            "normalization": "per 90 minutes for counting stats; rates as numerator/denominator, never average percentages without denominators",
            "report": "include raw observations, missingness, applied-attribute verification, tactic hash, and all deviations; do not attribute causality when controls differ",
        },
    }


def write_artifacts() -> dict:
    if not SOURCE_FMF.is_file():
        raise FileNotFoundError(f"read-only official tactical archive not found: {SOURCE_FMF}")
    archive = afe_codec.Archive(SOURCE_FMF.read_bytes())
    matches = [(i, e) for i, e in enumerate(archive.entries) if e["path"] == TACTIC_PREFIX]
    if len(matches) != 1:
        raise ValueError(f"expected exactly one observed TAC member {TACTIC_PREFIX!r}; found {len(matches)}")
    index, entry = matches[0]
    raw = archive.content[index]
    ast = tac_codec.decode_tac(raw)
    if tac_codec.encode_tac(ast) != raw:
        raise ValueError("tac_codec byte roundtrip failed")
    semantic = tac_semantic.decode_tac_semantic(raw)
    if tac_semantic.encode_tac_semantic(semantic) != raw:
        raise ValueError("tac_semantic byte roundtrip failed")

    paths = {"baseline": OUT / "match_meta" / "baseline" / "gegenpress_433.tac"}
    for name in ATTRIBUTES:
        paths[name.lower() + "_max"] = OUT / "match_meta" / (name.lower() + "_max") / "gegenpress_433.tac"
    for path in paths.values():
        safe_write(path, raw)
    if any(p.read_bytes() != raw for p in paths.values()):
        raise ValueError("staged TAC copies do not match the verified reference bytes")

    framework = make_framework(entry["path"], digest(raw))
    framework["staged_tac_samples"] = {arm: {"path": str(path.relative_to(OUT)), "sha256": digest(path.read_bytes()),
                                                   "bytes": path.stat().st_size, "roundtrip_diff": 0}
                                        for arm, path in paths.items()}
    framework["created_utc"] = datetime.now(timezone.utc).isoformat()
    safe_write(OUT / "match_meta" / "post_match_analysis_framework.json",
               (json.dumps(framework, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    header = "arm,fixture_id,seed,opponent,venue,player_uid,attribute_applied,minutes," + ",".join(METRICS[1:]) + "\n"
    safe_write(OUT / "match_meta" / "post_match_observations_template.csv", header.encode("utf-8"))
    md = [
        "# Probe C — Match-meta / IP-OOP tactical comparison scaffold", "",
        "**Status: partial; tactic reference and analysis framework staged, Editor Data test teams held.**", "",
        "The official Gegenpress 4-3-3 DM Wide TAC was extracted read-only from `simatch.fmf`, checked through both TAC codecs with exact byte roundtrip, and copied identically to the baseline and five attribute-arm directories. These are matched tactical controls, not modified TACs; their SHA-256 hashes must be identical.", "",
        "The requested player/team XML and FMF were not generated. Existing Editor Data tools explicitly hold standard XML conversion and FM27 user-FMF compatibility; using them to claim legal teams would require guessing. No game/editor process was started and no external directory was written.", "",
        "The JSON framework defines baseline plus Pace/Acceleration/Jumping/Finishing/Passing single-attribute arms and post-match metrics/paired analysis. Attribute value 20 is only the requested maximum; confirm the engine scale and verify the saved player values before analyzing results.", "",
        "See `post_match_analysis_framework.json` and `post_match_observations_template.csv`. No match observations are present yet.",
    ]
    safe_write(OUT / "match_meta" / "REPORT.md", ("\n".join(md) + "\n").encode("utf-8"))
    return {"status": framework["status"], "source_member": entry["path"], "tac_bytes": len(raw),
            "tac_sha256": digest(raw), "tac_samples": len(paths), "roundtrip_diff": 0,
            "team_editor_data_generated": False, "output": str(OUT / "match_meta")}


def selftest() -> None:
    assert len(ATTRIBUTES) == 5 and len(METRICS) >= 10
    assert len(make_framework("reference.tac", "0" * 64)["planned_arms"]) == 6
    if SOURCE_FMF.is_file():
        # Exercise actual codec on an existing official sample, without writing.
        a = afe_codec.Archive(SOURCE_FMF.read_bytes())
        found = [i for i, e in enumerate(a.entries) if e["path"] == TACTIC_PREFIX]
        assert len(found) == 1
        b = a.content[found[0]]
        assert tac_codec.encode_tac(tac_codec.decode_tac(b)) == b
        assert tac_semantic.encode_tac_semantic(tac_semantic.decode_tac_semantic(b)) == b


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--selftest", action="store_true", help="validate the matched-TAC roundtrip and framework")
    group.add_argument("--generate", action="store_true", help="stage matched TAC references and analysis framework")
    a = p.parse_args()
    try:
        if a.selftest:
            selftest()
            print("probe_match_meta selftest: PASS (Editor Data team generation remains held)")
            return 0
        print(json.dumps(write_artifacts(), ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
