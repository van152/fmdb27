#!/usr/bin/env python3
"""Fail-closed preflight for an FM27 CA/RCA editor-data probe factory.

This task intentionally does not synthesize standard Editor Data XML or a user
FMF: the repository's current codecs explicitly mark both transformations as
held. It emits an evidence inventory only, confined to the task's out folder.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

import fm27_config as cfg

OUT = cfg.SCRATCH_DIR / "w10_overnight_autonomy" / "a1_probe_factory_fmf" / "out"
VALIDATOR = cfg.SCRIPTS_DIR / "w4_06_xml_validator.py"
XML_CODEC = cfg.SCRIPTS_DIR / "w4_03_user_fmf_xml.py"
FMF_CODEC = cfg.SCRIPTS_DIR / "w4_04_user_fmf_codec.py"
PEOPLE_EXAMPLE = cfg.SCRIPTS_DIR / "w4_08_add_people.py"


def inventory() -> dict:
    xml_src = XML_CODEC.read_text(encoding="utf-8") if XML_CODEC.exists() else ""
    fmf_src = FMF_CODEC.read_text(encoding="utf-8") if FMF_CODEC.exists() else ""
    people_src = PEOPLE_EXAMPLE.read_text(encoding="utf-8") if PEOPLE_EXAMPLE.exists() else ""
    validator_src = VALIDATOR.read_text(encoding="utf-8") if VALIDATOR.exists() else ""
    facts = {
        "xml_codec_exists": XML_CODEC.is_file(),
        "xml_codec_declares_standard_xml_held": "standard_xml_closed=0" in xml_src and "standard XML / user FMF / binary XML held" in xml_src,
        "fmf_codec_exists": FMF_CODEC.is_file(),
        "fmf_codec_declares_standard_editor_xml_held": "standard Editor XML conversion not proven" in fmf_src,
        "fmf_codec_requires_observed_afe_template": "--template" in fmf_src and "not an FM27 compatibility claim" in fmf_src,
        "fm27_xml_validator_exists": VALIDATOR.is_file(),
        "fm27_xml_validator_mentions_import": "import" in validator_src.lower() if validator_src else False,
        "people_example_exists": PEOPLE_EXAMPLE.is_file(),
        "people_example_is_text_splice": "splitlines(keepends=True)" in people_src and "args.dst.write_text" in people_src,
        "people_example_has_attribute_position_foot_writers": any(k in people_src for k in ("P_RCA", "P_ATTR", "P_POS", "P_FOOT")),
    }
    blockers = []
    if not facts["xml_codec_declares_standard_xml_held"]:
        blockers.append("standard XML held status could not be confirmed in w4_03")
    if not facts["fmf_codec_declares_standard_editor_xml_held"]:
        blockers.append("standard Editor XML held status could not be confirmed in w4_04")
    if facts["fm27_xml_validator_exists"]:
        blockers.append("validator exists; its contract requires manual assessment before generation")
    else:
        blockers.append("requested w4_06_xml_validator.py is absent (only w4_06_headless_rule_tester.py exists)")
    blockers.append("w4_04 FMF writer requires an observed AFE template and explicitly disclaims FM27 compatibility")
    blockers.append("w4_08 only demonstrates a player-create text splice; it does not establish CA/RCA, position, or foot update records")
    blockers.append("no FM27 standard Editor XML record template or FM27 user-FMF acceptance roundtrip is established")
    return {
        "task": "A1 probe factory / probe A CA-RCA",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "status": "held_no_probe_artifacts_generated",
        "scope": "read-only preflight; no game/editor directory access or writes",
        "evidence": facts,
        "blockers": blockers,
        "required_before_generation": [
            "Provide/identify the actual w4_06_xml_validator.py and its invocation contract.",
            "Establish one FM27 Editor Data XML fixture containing known player updates, including CA/RCA, positions and foot fields.",
            "Establish an FM27 user-data FMF template and prove Editor import/repack roundtrip; do not substitute resource_fmf().",
            "Then derive field/property IDs and value types from the fixture or statically closed schema, and generate independently varied records.",
        ],
        "planned_probe_matrix": {
            "controlled_baseline_players": 1,
            "single_attribute_gradient_items": 54,
            "position_gradient_items": 14,
            "left_foot_values": list(range(1, 21)),
            "right_foot_values": list(range(1, 21)),
            "note": "planned only; no XML/FMF generated because legal update-record syntax is not established",
        },
    }


def save_report(doc: dict) -> None:
    root = OUT.resolve()
    root.mkdir(parents=True, exist_ok=True)
    report = root / "probe_ca_rca_preflight.json"
    report.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lines = [
        "# A1 Probe A — CA/RCA zero-error probe factory",
        "",
        "**Status: HELD — no candidate XML or FMF was generated.**",
        "",
        "This is a fail-closed result, not a successful probe-generation run. The existing `w4_03_user_fmf_xml.py` explicitly holds standard Editor XML; `w4_04_user_fmf_codec.py` refuses standard XML conversion without its diagnostic flag and requires an observed AFE template that it does not claim is FM27-compatible. `w4_01_fmf_codec.resource_fmf()` creates a resource archive, explicitly not the Editor Data save format.",
        "",
        "The requested `scripts/w4_06_xml_validator.py` is absent; the similarly named `w4_06_headless_rule_tester.py` is an Editor-process/L4 tester, not the requested XML validator. `w4_08_add_people.py` demonstrates a text-spliced create-person record set, but does not establish update records for CA/RCA, positions or left/right foot.",
        "",
        "Therefore generating 54 attribute, 14 position and 40 foot-gradient updates or packaging them as an importable FM27 user FMF would require guessing. No guessed bytes were emitted. All outputs are confined to this task's scratch `out/` directory.",
        "",
        "See `probe_ca_rca_preflight.json` for machine-readable evidence and prerequisites.",
        "",
        "L1/L2/L3: no candidate roundtrip or Editor import performed; no compatibility claim. External game/editor paths were not written or launched.",
    ]
    (root / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (root / "DONE.md").write_text("A1 preflight complete; requested probe generation held because legal FM27 update XML and user-FMF roundtrip are not established. No probe XML/FMF artifacts created.\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selftest", action="store_true", help="run read-only format-closure preflight")
    parser.add_argument("--generate", action="store_true", help="request generation; fails closed while format is held")
    args = parser.parse_args()
    if args.selftest == args.generate:
        parser.error("choose exactly one of --selftest or --generate")
    try:
        doc = inventory()
        save_report(doc)
        print(json.dumps({"status": doc["status"], "report": str(OUT / "REPORT.md"),
                          "blockers": doc["blockers"]}, ensure_ascii=False, indent=2))
        # The preflight's own checks passed, but generation remains explicitly held.
        return 1 if args.generate else 0
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
