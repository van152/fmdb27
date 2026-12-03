#!/usr/bin/env python3
"""Fail-closed preflight for the FM27 training/personality/age-growth probe.

No standard Editor Data XML or user-FMF is synthesized until the actual
FM27 update-record and import roundtrip formats are established.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import fm27_config as cfg

OUT = cfg.SCRATCH_DIR / "w10_overnight_autonomy" / "a1_probe_factory_fmf" / "out"
SCRIPTS = cfg.SCRIPTS_DIR


def preflight() -> dict:
    w3 = SCRIPTS / "w4_03_user_fmf_xml.py"
    w4 = SCRIPTS / "w4_04_user_fmf_codec.py"
    validator = SCRIPTS / "w4_06_xml_validator.py"
    add_people = SCRIPTS / "w4_08_add_people.py"
    s3 = w3.read_text(encoding="utf-8") if w3.exists() else ""
    s4 = w4.read_text(encoding="utf-8") if w4.exists() else ""
    s8 = add_people.read_text(encoding="utf-8") if add_people.exists() else ""
    return {
        "task": "A1 probe factory / probe B training, hidden personality and age growth",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "status": "held_no_probe_artifacts_generated",
        "requested_matrix": {
            "clones": 80,
            "common_base_attributes": "identical across all clones",
            "hidden_personality_gradients": 8,
            "age_gradient": list(range(16, 35)),
            "baseline_controls": "included",
        },
        "evidence": {
            "standard_editor_xml_held": "standard XML / user FMF / binary XML held" in s3,
            "user_fmf_writer_held": "user FMF writer is not statically closed" in s3,
            "standard_xml_to_fmf_held": "standard Editor XML conversion not proven" in s4,
            "afe_template_not_fm27_claim": "not an FM27 compatibility claim" in s4,
            "requested_xml_validator_present": validator.is_file(),
            "add_people_example_establishes_only_create_records": "一次创建" in s8 and "P_CA" in s8,
        },
        "blockers": [
            "Standard Editor Data XML update syntax and FM27 user-FMF import/repack roundtrip remain held by the existing codecs.",
            "scripts/w4_06_xml_validator.py is absent; the headless rule tester is not an XML validator.",
            "w4_08_add_people.py demonstrates selected create-person fields, not update records for eight hidden personality fields or age-dependent growth fields.",
            "No evidence-backed mapping of the requested hidden personality properties to standard XML field IDs/types was established; generating them would require guessing.",
            "Ages 16..34 require a proven DOB/age representation and a stable control-player creation/update pattern; neither is established for this task.",
        ],
        "required_before_generation": [
            "An actual FM27 Editor Data XML fixture with known updates for the requested hidden-personality fields and age/DOB.",
            "A compatible FM27 user-FMF template and verified Editor import roundtrip, plus the requested validator's actual path/contract.",
            "Evidence-backed property IDs, XML node types, identity/version/random-ID rules, and an explicit definition of the 80-probe allocation across 8 fields and ages 16..34.",
        ],
        "safety": "No XML/FMF created; no game/editor directories written or processes started.",
    }


def emit(doc: dict) -> None:
    out = OUT.resolve()
    out.mkdir(parents=True, exist_ok=True)
    (out / "probe_training_growth_preflight.json").write_text(
        json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    text = [
        "# Probe B — training, hidden personality and age growth",
        "",
        "**Status: HELD — no candidate XML or FMF generated.**",
        "",
        "The existing codecs explicitly hold standard Editor Data XML and user-FMF compatibility. The requested XML validator is absent. `w4_08_add_people.py` is evidence only for a limited player-creation record set; it does not establish update records for hidden personality fields or age growth. Consequently, an 80-player data set would not be a verified legal FM27 probe and is not emitted.",
        "",
        "The requested matrix (80 clones, eight hidden personality gradients, ages 16–34 and controls) is recorded as a plan in `probe_training_growth_preflight.json`. It is not evidence of a generated or importable probe.",
        "",
        "No game/editor paths were written and no processes were started. See the JSON for blockers and prerequisites.",
    ]
    (out / "probe_training_growth_REPORT.md").write_text("\n".join(text) + "\n", encoding="utf-8")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--selftest", action="store_true", help="check the held-format preflight")
    g.add_argument("--generate", action="store_true", help="request probe generation; held formats fail closed")
    a = p.parse_args()
    try:
        doc = preflight()
        emit(doc)
        print(json.dumps({"status": doc["status"], "output": str(OUT), "blockers": doc["blockers"]},
                         ensure_ascii=False, indent=2))
        return 1 if a.generate else 0
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
