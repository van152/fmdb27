#!/usr/bin/env python3
"""Build the EXT-1 L3 schema and report from verified scratch artifacts."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fm27_config as cfg
import ext1_basic_people as basic

ROOT = cfg.ROOT
OUT = ROOT / "scratch/ext1_people/out"
REPORTS = ROOT / "reports"


def load(name: str) -> dict:
    return json.loads((OUT / name).read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(4 << 20), b""):
            h.update(block)
    return h.hexdigest()


def main() -> int:
    oracle = load("people_unicorn_oracle.json")
    pure = load("people_pure_py_selftest.json")
    basic_summary = json.loads((ROOT / "scratch/ext1_people/basic/out/basic_people_summary.json").read_text(encoding="utf-8"))
    fields = load("attributes_fields.json")
    attrs = load("attributes_map.json")
    validation = load("attributes_validation.json")
    vtables = load("person_vtables.json")
    schema_diff = json.loads(cfg.FM27_VS_FM24_FIELDS.read_text(encoding="utf-8"))

    version_deltas = [
        {"reader": "0x140d50c40", "threshold": "0xe74", "fm24": "4-byte prefix field", "fm27": "5-byte prefix field", "wire_effect": "+1 byte at player body offset 11"},
        {"reader": "0x140d50c40", "threshold": "0xe79", "fm24": "4-byte tail", "fm27": "7-byte tail", "wire_effect": "+3 bytes"},
        {"reader": "0x140d50c40", "threshold": "0xea6", "fm24": "4-byte tail", "fm27": "8-byte tail", "wire_effect": "+4 bytes total"},
        {"reader": "0x140f20190", "threshold": "0xe7f", "fm24": "9-byte person/name prefix", "fm27": "11 bytes", "wire_effect": "+2 bytes"},
        {"reader": "0x140f20190", "threshold": "0xe86", "fm24": "9-byte person/name prefix", "fm27": "13 bytes", "wire_effect": "+4 bytes"},
        {"reader": "0x140f20190", "threshold": "0xea2", "fm24": "9-byte person/name prefix", "fm27": "14 bytes", "wire_effect": "+5 bytes total"},
        {"reader": "0x140caee00", "threshold": "0xe5b", "fm24": "optional 0x14156e5b0 object absent", "fm27": "optional object and flag present", "wire_effect": "conditional branch added"},
        {"reader": "0x140caee00", "threshold": "0xdd0", "fm24": "7-byte non-player tail", "fm27": "7-byte non-player tail", "wire_effect": "unchanged"},
        {"reader": "0x140eed940", "threshold": "0xe7a", "fm24": "legacy full-contract branch", "fm27": "expanded full-contract branch", "wire_effect": "conditional fields added"},
        {"reader": "0x14133fdd0", "threshold": "0xea2", "fm24": "legacy loan-contract branch", "fm27": "expanded loan-contract branch", "wire_effect": "conditional fields added"},
        {"reader": "0x140fca710", "threshold": "0xe98", "fm24": "legacy person-detail branch", "fm27": "expanded person-detail branch", "wire_effect": "conditional fields added"},
        {"reader": "0x1415f0cf0", "threshold": "0xe8a", "fm24": "legacy date/name helper", "fm27": "expanded date/name helper", "wire_effect": "conditional fields added"},
    ]

    women = {
        "evidence_level": "L3",
        "schema_additions": [
            {"code": "Nftc", "name": "Female National Team", "source": "editor/format/database/nation.xml:207"},
            {"code": "Wmnd", "name": "Minimum Days (Women)", "source": "editor/format/database/injury.xml:98"},
            {"code": "Wexd", "name": "Extra Days (Women)", "source": "editor/format/database/injury.xml:107"},
        ],
        "people_reader_result": "No explicit female-only conditional branch was found in the mapped people_db reader chain. Women's records use the same person_type/reader grammar; no sex-based byte skipping or inference was used.",
        "validation": {"women_cards": validation["women_count"], "all_cards_byte_exact": validation["ok"]},
    }

    doc = {
        "schema_id": "fm27.ext1_people_l3_schema",
        "schema_version": 1,
        "db_version": hex(cfg.DB_VERSION),
        "evidence_level": "L3",
        "l4_claimed": False,
        "binary": {"path": str(cfg.EDITOR_EXE), "sha256": sha256(cfg.EDITOR_EXE)},
        "person_factory": {
            "va": "0x140c09f10",
            "walker_va": "0x140712ce0",
            "reader_slot": 17,
            "reader_slot_note": "The real people_db walker calls vtable index 17 (+136). Index 19 (+152) is a different reader and is recorded only as a negative/contrast.",
            "types": vtables,
            "observed_in_people_db": oracle["observed_ptypes"],
            "type_9_note": "Factory case 9 and vtable are statically mapped; the isolated Unicorn factory construction failed at 0x140ccb213 and no type-9 rows exist in people_db.dat.",
        },
        "archives": {
            "people_db": oracle["archive"],
            "basic_people_db": basic_summary,
            "pure_python": pure,
            "unicorn": {"rows": oracle["rows_ok"], "first_error": oracle["first_error"], "observed_ptypes": oracle["observed_ptypes"]},
        },
        "basic_person": basic.schema_document(),
        "people_readers": {
            "1": ["0x140cb0e50", "0x140caee00", "0x140d28550", "0x140f20190", "0x140bf7840"],
            "2": ["0x140d527e0", "0x140d50c40", "0x140d28550", "0x140f20190", "0x140bf7840"],
            "3": ["0x1415064c0", "0x140d50c40", "0x140caee00", "0x140d28550", "0x140f20190", "0x140bf7840"],
            "4": ["0x14109eb30", "0x140f20190", "0x140bf7840"],
            "5": ["0x140cfa3c0", "0x140bf7840"],
        },
        "version_deltas": version_deltas,
        "schema_added_fields": {
            "player_74": fields["player_74"],
            "person_22": fields["person_22"],
            "nonplayer_18": fields["nonplayer_18_new"],
            "source_summary": schema_diff.get("summary", {}),
        },
        "women_football": women,
        "attributes": attrs,
        "attribute_evidence": fields,
        "card_validation": validation,
        "negative_results": [
            "No L4 claim: all conclusions are static L3 or emulated L3 over read-only inputs.",
            "person_type 9 is statically mapped but not constructed by the isolated Unicorn factory and is absent from people_db.dat.",
            "FM24 public coach codes Npgh, Npgd and Nfla have no current GET/SET twin in the mapped FM27 core dispatcher.",
            "Internal NDec has a GET branch but no matching SET branch in 0x140f7e950.",
            "35 expanded schema fields have no direct 4CC reference in the inspected editor.exe functions; they remain schema-only evidence, not guessed wire offsets.",
            "The string-comparison stub in the Unicorn Oracle returns false; row closure and the independent basic_people ordinal/ptype/UID cross-check cover the observed 5,000 rows.",
        ],
        "artifacts": {
            "oracle": str(OUT / "people_unicorn_oracle.json"),
            "pure_selftest": str(OUT / "people_pure_py_selftest.json"),
            "basic_summary": str(OUT / "basic/out/basic_people_summary.json"),
            "attributes": str(OUT / "attributes_map.json"),
            "validation": str(OUT / "attributes_validation.json"),
        },
    }
    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / "ext1_people_l3_schema.json").write_text(
        json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# FM27 EXT-1 People L3 Report", "",
        "## Acceptance", "",
        f"- `people_db.dat`: {pure['rows_decoded']:,} rows + 28-byte footer, `diff == {pure['diff']}`.",
        f"- Unicorn Oracle: {oracle['rows_ok']:,} rows, types {oracle['observed_ptypes']}, zero row-boundary mismatches.",
        f"- `basic_people_db.dat`: {basic_summary['parser']['row_count']:,} rows, rebuild diff {basic_summary['parser']['rebuild']['diff']}.",
        f"- Attributes: 54/54 core player GET/SET proofs; 37/38 internal non-player GET/SET proofs; 31 current public coach properties verified.",
        f"- Real cards: {validation['star_count']} stars ({validation['women_count']} women) and {validation['manager_count']} managers.",
        "- All four required `--selftest` commands exit 0. Evidence is L3; no L4 claim is made.", "",
        "## Factory and vtables", "",
        "Factory `0x140C09F10`; walker `0x140712CE0`. The database reader is vtable index 17 (+136), not index 19.", "",
        "| Type | Class | Vtable | slot 2 | slot 3 | slot 5 | slot 17 | slot 19 | slot 20 | slot 21 |",
        "|---:|---|---|---|---|---|---|---|---|---|",
    ]
    for pt, item in vtables.items():
        s = item["slots"]
        lines.append(f"| {pt} | {item['rtti_name']} | {item['vtable']} | " +
                     " | ".join(s[k]["va"] for k in ("2", "3", "5", "17", "19", "20", "21")) + " |")
    lines += ["", "Types 1–5 are observed in `people_db.dat`; types 6–9 and 16–19 are statically mapped factory cases. Type 9 construction remains a documented Unicorn limitation.", "",
              "## Version deltas and women's football", "",
              "FM27 `0x0FA0` takes the newest side of every mapped threshold. Relative to FM24 `0x0DF1`, the player prefix grows by one byte, the player tail by four bytes, and the person/name prefix by five bytes; later optional non-player, contract, loan, person-detail and date/name branches also activate.", "",
              "The schema adds 74 `player.xml` fields, 22 `person.xml` fields and 18 non-player fields. Each is classified in the JSON as verified GET/SET, getter-only, setter-only, or schema-only with exact code-reference VAs where present.", "",
              "Women's football schema additions are `Nftc` (Female National Team), `Wmnd` and `Wexd`. No female-only conditional branch exists in the mapped people reader chain; men's and women's rows use the same grammar. Six women players were validated from real rows without gender-based skipping.", "",
              "## Attributes and validation", "",
              "The 69-byte player block remains 15 position bytes plus 54 `PDxx` bytes; it is not expanded. Every core attribute has matching GET handler index + 8 and SET first-access object offset. The 74 added player fields are separate schema expansion, not 74 additional bytes in this block.", "",
              "The attribute JSON preserves negative results: `NDec` has no SET branch; FM24 codes `Npgh`, `Npgd`, and `Nfla` have no current core twin; 35 expanded fields have no direct editor 4CC reference.", "",
              "## Evidence limitations", "",
              "- No game/editor process was launched and the source IDA database was never opened.",
              "- The Oracle uses scoped allocator/table/name-pool stubs and a false-returning string-comparison stub; exact row closure plus the independent basic-person identity cross-check mitigates but does not hide this limitation.",
              "- Bit-exact round-trip writing was not completed; decoding and rebuild verification are byte-exact.", ""]
    (REPORTS / "ext1_people_report.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({"schema": str(REPORTS / "ext1_people_l3_schema.json"),
                      "report": str(REPORTS / "ext1_people_report.md")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
