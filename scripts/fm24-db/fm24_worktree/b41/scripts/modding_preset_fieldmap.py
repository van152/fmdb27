#!/usr/bin/env python3
"""Incrementally map FM24 competition-preset fields using the decoded corpus.

Inputs are read-only: reports/editor_presets/presets_semantics/*.json,
reports/editor_presets/presets_semantics/presets_semantics_index.json,
reports/editor_schema/master.json and enum_extras.json. Outputs are confined to
reports/editor_presets/.

Run with: python -I scripts/modding_preset_fieldmap.py
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import re
import statistics
from pathlib import Path
from typing import Any, Iterator

ROOT = Path(__file__).resolve().parents[1]
SEM_DIR = ROOT / "reports" / "editor_presets" / "presets_semantics"
INDEX_PATH = SEM_DIR / "presets_semantics_index.json"
SCHEMA_PATH = ROOT / "reports" / "editor_schema" / "master.json"
EXE_ENUMS_PATH = ROOT / "reports" / "editor_schema" / "enum_extras.json"
OUT_JSON = ROOT / "reports" / "editor_presets" / "preset_field_map.json"
OUT_MD = ROOT / "reports" / "editor_presets" / "PRESET_FIELDS_V2.md"

CONTAINER_FIELD_ENUMS: dict[str, dict[str, str]] = {
    "dats": {"hdty": "spcd", "sfty": "spcd", "fxor": "fixture_order"},
    "fxds": {"strl": "nstr", "spld": "spcd"},
    "stvd": {"spld": "spcd", "tvty": "tvts", "tvmt": "tvmt"},
    "hlps": {"subr": "subs"},
    "MtTv": {"tvty": "tvts"},
}
CONTAINER_FIELD_BIT_ENUMS: dict[str, dict[str, str]] = {
    "dats": {"dtfl": "Dflg"},
    "hlps": {"dtfl": "Dflg"},
}
SCHEMA_FIELD_REFERENCES: dict[str, dict[str, str]] = {
    "dats": {"group": "advanced/league schedule.xml", "group_id": "lgsh", "field": "dates"},
    "fxds": {"group": "advanced/fixture dates.xml", "group_id": "fxds", "field": "fixture_dates"},
    "stvd": {"group": "advanced/league schedule.xml", "group_id": "lgsh", "field": "special_tv_dates"},
    "hlps": {"group": "advanced/comp.xml", "group_id": "acmp", "field": "helpers"},
}

CONTAINER_INFO: dict[str, dict[str, Any]] = {
    "dats": {
        "meaning": "schedule date rules (list under sche)",
        "target": "advanced/league schedule.xml#lgsh.dates",
        "confidence": "high",
        "evidence_strength": "schema list-item + enum/date-domain hits + schedule context",
        "evidence": [
            "The decoded field is a list under stage schedule records (stgs/sche or stgs/gpdt/sche).",
            "Its children align with advanced/league schedule.xml#lgsh.dates; weekday/calendar and special-date domains cross-check the interpretation.",
        ],
    },
    "fxds": {
        "meaning": "fixture-date definitions or typed fixture-date references",
        "target": "advanced/fixture dates.xml#fxds.fixture_dates",
        "confidence": "high",
        "evidence_strength": "schema rule-group + enum-domain and calendar-weekday hits",
        "evidence": [
            "The record id fxds is the id of the editor rule group advanced/fixture dates.xml#fxds.fixture_dates.",
            "Rows carry calendar date, time, stadium, division bounds, and stage keys; strl hits nstr and the encoded weekday agrees with the concrete calendar date.",
        ],
    },
    "stvd": {
        "meaning": "special television-date rules",
        "target": "advanced/league schedule.xml#lgsh.special_tv_dates",
        "confidence": "high",
        "evidence_strength": "schema list-item + three enum-domain hits + schedule context",
        "evidence": [
            "Occurs inside schedule records and contains special-date ids plus TV type/match-type enums, match counts, and times.",
            "spld values hit spcd; tvty/tvmt hit tvts/tvmt; field shapes match advanced/league schedule.xml#lgsh.special_tv_dates.",
        ],
    },
    "hlps": {
        "meaning": "competition helper rules",
        "target": "advanced/comp.xml#acmp.helpers",
        "confidence": "high",
        "evidence_strength": "schema list-item shape + nested fixture-date references",
        "evidence": [
            "advanced/comp.xml#acmp.helpers defines Helpers and the observed finals_comp/date/alternative_dates members.",
            "aldt entries contain fixture-date references and replacement-date records, matching helpers.alternative_dates.",
        ],
    },
    "cftp": {
        "meaning": "custom round-robin fixture opponent matrix",
        "target": "preset-only; no direct editor field-code equivalent established",
        "confidence": "high",
        "evidence_strength": "cross-member structural invariant (not an editor schema-field match)",
        "evidence": [
            "Across 190 rows, each tNNN cell decodes as a signed 8-bit opponent slot; nonzero opponents pair reciprocally with opposite signs.",
            "188/190 rows satisfy the complete round matching invariant (including one bye in odd-sized rows); the other two are partial rows.",
        ],
    },
    "AfxD": {
        "meaning": "year-conditioned fixture-date-set wrapper (exact acronym expansion provisional)",
        "target": "wrapper around fixture_dates rows plus start/end/base-year controls; no direct editor container code established",
        "confidence": "high",
        "evidence_strength": "nested schema target + calendar-domain hit + year-control context (label caveat)",
        "evidence": [
            "Contains fxds rows matching the advanced/fixture dates.xml fixture_dates item schema; concrete weekday/date pairs validate across the corpus.",
            "Repeated start/end/base-year controls group those rows into conditional date sets; this establishes the structural role, not the literal acronym expansion.",
        ],
    },
    "MtTv": {
        "meaning": "television revenue/share allocation",
        "target": "no direct schema target established",
        "confidence": "medium",
        "evidence_strength": "value-shape/context only; no direct schema target",
        "evidence": [
            "Rows combine a percentage, cash amount, currency id, TV type, and stage-name reference.",
            "This supports a TV-rights allocation interpretation; exact calculation/recipient semantics remain unverified.",
        ],
    },
}

# Mappings that supplement the existing schema-code pass. Each entry has a
# context gate; code spellings alone are never treated as proof.
FIELD_RULES: dict[str, dict[str, Any]] = {
    "mnsn": {"target": "main_stage_name (stage-name DB reference)", "confidence": "high", "source": "PRESET_CONVERSION.md stage-name reference mapping; stable stage-name ids across date/ranking records"},
    "sbsn": {"target": "sub_stage_name (stage-name DB reference)", "confidence": "high", "source": "PRESET_CONVERSION.md stage-name reference mapping; stable stage-name ids across date/ranking records"},
    "strl": {"target": "stadium_rules enum", "confidence": "high", "enum": "strl/nstr", "source": "Value-domain overlap with schema stadium enums strl/nstr; fixture-date/offset-date/rule context"},
    "hidl": {"target": "highest_division_level", "confidence": "high", "source": "advanced/fixture dates.xml and advanced/comp.xml field names; fixture-date bounds"},
    "lwdl": {"target": "lowest_division_level", "confidence": "high", "source": "advanced/fixture dates.xml and advanced/comp.xml field names; fixture-date bounds"},
    "crk": {"target": "current ranking level", "confidence": "high", "parents": ["rank", "wrnk", "lrnk", "rklp"], "source": "rank/wrnk/lrnk record shape documented in PRESET_CONVERSION.md"},
    "hgrk": {"target": "highest ranking level", "confidence": "high", "parents": ["rank", "wrnk", "lrnk", "rklp"], "source": "rank/wrnk/lrnk record shape documented in PRESET_CONVERSION.md"},
    "lwrk": {"target": "lowest ranking level", "confidence": "high", "parents": ["rank", "wrnk", "lrnk", "rklp"], "source": "rank/wrnk/lrnk record shape documented in PRESET_CONVERSION.md"},
    "nmmt": {"target": "number_matches", "confidence": "high", "source": "Repeated integer match counts in round, TV-date, special-TV-date, and offset-date records; PRESET_CONVERSION mapping"},
    "tvmt": {"target": "matches_type enum", "confidence": "high", "enum": "tvmt", "parents": ["tvds", "stvd"], "source": "Exact schema enum tvmt domain and TV-date record context"},
    "ndow": {"target": "new_day_of_week", "confidence": "high", "parents": ["tvds", "stvd", "mtdy"], "source": "Paired original/new weekday values in schedule TV-date and match-day rows"},
    "ntim": {"target": "new_time", "confidence": "high", "parents": ["tvds", "stvd", "mtdy"], "source": "24-hour time values paired with new weekday/TV fields; schema time type"},
    "dyof": {"target": "day_offset", "confidence": "high", "parents": ["ofsd", "dat2"], "source": "Offset-date record context and matching editor day_offset field"},
    "mtrl": {"target": "match_rules bit field", "confidence": "high", "enum": "mtrl", "source": "PRESET_CONVERSION.md bitfield verification against schema enum mtrl"},
    "drrl": {"target": "draw_rules bit field", "confidence": "high", "enum": "drls", "source": "PRESET_CONVERSION.md bitfield verification against schema enum drls"},
    "subr": {"target": "subs_rules enum", "confidence": "high", "enum": "subs", "parents": ["stgs", "rnds", "srnd", "hlps", "rsvl"], "source": "Observed ids match master.json enum subs; EXE_ENUMS.md/enum_extras.json independently recover the complete 82-id editor.exe .rdata table"},
    "nrds": {"target": "number_rounds", "confidence": "high", "source": "Round-count field in stage/group preset records; PRESET_CONVERSION mapping"},
    "nmlg": {"target": "number_legs", "confidence": "high", "parents": ["rnds", "pspl"], "source": "Round records and values 1/2; PRESET_CONVERSION mapping"},
    "nmrp": {"target": "number_replays", "confidence": "high", "source": "Round records; PRESET_CONVERSION mapping"},
    "nmxt": {"target": "number_extra_teams", "confidence": "high", "parents": ["rnds", "stgs"], "source": "Round/stage records; PRESET_CONVERSION mapping"},
    "sort": {"target": "sort_rules enum list", "confidence": "high", "enum": "srrl", "source": "All list items are checked against schema enum srrl"},
    "rkli": {"target": "ranking_level_info list", "confidence": "high", "source": "Root access/qualification list and emitted ranking_level_info rows in PRESET_CONVERSION.md"},
    "przm": {"target": "prize_money record/list", "confidence": "high", "source": "Prize records contain cash/currency or ranking-based amounts; PRESET_CONVERSION mapping"},
    "brpd": {"target": "break_periods list", "confidence": "high", "source": "Schedule record shape and advanced/league schedule.xml#lgsh.break_periods"},
    "ctmp": {"target": "cup_tie_mappings list", "confidence": "high", "source": "Round child shape matches advanced/cup round.xml#cprn.cup_tie_mappings"},
    "sche": {"target": "schedule record", "confidence": "high", "parents": ["stgs", "gpdt"], "source": "Stage/group schedule subrecord; matches advanced/league schedule.xml#lgsh"},
    "mtdy": {"target": "match_days list", "confidence": "high", "parents": ["sche"], "source": "Weekday/time child records match advanced/league schedule.xml#lgsh.match_days"},
    "tvds": {"target": "tv_dates list", "confidence": "high", "parents": ["sche", "rnds"], "source": "TV type, match type, weekday, time, and match-count fields match schedule/cup-round TV-date schemas"},
    "ofsd": {"target": "offset_dates list", "confidence": "high", "parents": ["sche", "dats", "date", "dat2", "rnds"], "source": "Day-offset/time/stadium/match-count shape matches schedule and round offset_dates schemas"},
    "fxor": {"target": "fixture_order enum", "confidence": "high", "enum": "fixture_order", "parents": ["dats", "sche", "stgs"], "source": "Observed numeric domain matches schema enum fixture_order"},
    "CfOD": {"target": "calculate_from_other_date record", "confidence": "high", "source": "Field occurs inside fixture-date rows; spelling and record shape match advanced/fixture dates.xml"},
    "dtfl": {"target": "date_flags bit field (candidate)", "confidence": "medium", "enum": "Dflg", "parents": ["dats", "fxds", "aldt"], "source": "Context/code point to date flags; some values decompose against Dflg, but many have residual bits absent from the extracted enum"},
    "hdty": {"target": "holiday_day_type enum", "confidence": "high", "enum": "spcd", "parents": ["dats"], "source": "Holiday-date context and values in schema enum spcd"},
    "sfty": {"target": "special_date enum", "confidence": "high", "enum": "spcd", "parents": ["dats"], "source": "Observed Boxing Day string matches schema enum spcd"},
    "rmic": {"target": "remove_if_clash boolean", "confidence": "high", "parents": ["dats"], "source": "Boolean field in schedule dates; field name abbreviation and lgsh.dates schema"},
    "rmnn": {"target": "remove_if_not_needed boolean", "confidence": "high", "parents": ["dats"], "source": "Boolean field in schedule dates; field name abbreviation and lgsh.dates schema"},
    "cchp": {"target": "cont_cup_high_priority boolean", "confidence": "high", "parents": ["dats"], "source": "Acronym expands to the exact lgsh.dates schema field; boolean values"},
    "idwi": {"target": "if_day_of_week_is", "confidence": "high", "parents": ["dats"], "source": "Weekday-valued field in date-rule rows; matches lgsh.dates.if_day_of_week_is"},
    "amst": {"target": "all_matches_at_same_time boolean", "confidence": "high", "parents": ["dats"], "source": "Boolean field and exact lgsh.dates field name"},
    "aldt": {"target": "alternative_dates list", "confidence": "high", "parents": ["hlps"], "source": "Competition helper schema and fixture-date/new-date child records"},
    "fnlc": {"target": "finals_comp reference", "confidence": "high", "parents": ["hlps"], "source": "Competition helper schema defines finals_comp; typed record contains comp reference"},
    "nwdt": {"target": "replacement/new date record", "confidence": "medium", "parents": ["aldt"], "source": "Appears as the replacement date beside an fxds reference; exact serialized editor field not identified"},
    "dyad": {"target": "day_to_avoid", "confidence": "high", "parents": ["stvd"], "source": "Weekday-valued field in special-TV-date records; matches lgsh.special_tv_dates.day_to_avoid"},
    "bsyi": {"target": "base_year_interval (candidate)", "confidence": "medium", "parents": ["AfxD"], "source": "Base-year control adjacent to bsyr and fixture-date list; sentinel/domain details remain unresolved"},
}

DAY_NAMES = {1: "Sun", 2: "Mon", 3: "Tue", 4: "Wed", 5: "Thu", 6: "Fri", 7: "Sat"}
MONTH_NAMES = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def iter_fields(node: Any, ancestors: tuple[str, ...] = ()) -> Iterator[tuple[dict[str, Any], tuple[str, ...]]]:
    if isinstance(node, dict):
        code = node.get("c")
        yield node, ancestors
        next_ancestors = ancestors + ((code,) if isinstance(code, str) else ())
        for key in ("f", "items"):
            value = node.get(key)
            if isinstance(value, list):
                for child in value:
                    yield from iter_fields(child, next_ancestors)
    elif isinstance(node, list):
        for child in node:
            yield from iter_fields(child, ancestors)


BASELINE_INFERRED_CODES = {
    "vers", "ygap", "bsyr", "styr", "styo", "enyo", "stmn", "enmn", "dyom", "dyow",
    "dtrn", "hssd", "drdt", "stdt", "endt", "wrnk", "stnm", "nati", "date", "SqSl",
    "file", "EdBr", "EdDt", "SubF", "Bran", "DBID", "Nnat", "comp", "ftye", "XSvC",
    # Context collision overrides used by the original semantics index.
    "indx", "cash", "curr",
}


def field_status(node: dict[str, Any]) -> str:
    sem_type = str(node.get("_sem_type", ""))
    if sem_type.startswith("tag:"):
        return "tag"
    # The compact semantic JSON intentionally omits `_inferred`; reproduce the
    # index's code-level inference classification, including codes that also
    # have a same-spelling schema definition (e.g. styr and dyow).
    if node.get("c") in BASELINE_INFERRED_CODES or sem_type.startswith("inferred:"):
        return "inferred"
    if "_sem" in node:
        return "schema"
    return "unknown"


def member_kind(doc: dict[str, Any]) -> str:
    """The root ftye value mirrors the decoded DBC mode/kind byte."""
    for node in doc.get("root_fields", []):
        if isinstance(node, dict) and node.get("c") == "ftye":
            return str(node.get("v", "unknown"))
    return str(doc.get("mode", "unknown"))


def has_parent(ancestors: tuple[str, ...], parents: list[str]) -> bool:
    return any(parent in ancestors for parent in parents)


def known_container_mapping(code: str | None, node: dict[str, Any], ancestors: tuple[str, ...]) -> dict[str, Any] | None:
    if code == "dats" and "sche" in ancestors:
        return {"target": "schedule.dates", "confidence": "high", "source": "advanced/league schedule.xml#lgsh.dates; list is nested under sche"}
    if code == "fxds":
        target = "fixture_dates" if node.get("t") == "list" else "fixture_date reference/record"
        return {"target": target, "confidence": "high", "source": "advanced/fixture dates.xml rule-group id and matching calendar/reference shape"}
    if code == "stvd" and "sche" in ancestors:
        return {"target": "schedule.special_tv_dates", "confidence": "high", "source": "advanced/league schedule.xml#lgsh.special_tv_dates and enum/domain cross-checks"}
    if code == "hlps":
        return {"target": "competition.helpers", "confidence": "high", "source": "advanced/comp.xml#acmp.helpers"}
    if code == "cftp" and ("stgs" in ancestors or "gpdt" in ancestors):
        return {"target": "custom fixture opponent matrix", "confidence": "high", "source": "188/190 reciprocal signed-opponent round rows"}
    if code == "AfxD":
        return {"target": "year-conditioned fixture-date-set wrapper", "confidence": "high", "source": "Nested fxds schema-valid rows plus start/end/base-year controls; exact acronym expansion remains provisional"}
    if code == "MtTv":
        return {"target": "television revenue/share allocation", "confidence": "medium", "source": "percentage + cash + currency + stage-reference value shape"}
    return None


def field_mapping(node: dict[str, Any], ancestors: tuple[str, ...]) -> dict[str, Any] | None:
    code = node.get("c")
    direct = known_container_mapping(code, node, ancestors)
    if direct:
        return direct

    # Matrix cells encode signed opponent indices (u8 interpreted as int8).
    if "cftp" in ancestors and isinstance(code, str) and re.fullmatch(r"t\d{3}", code):
        return {"target": "opponent slot for team-slot column; sign is home/away polarity", "confidence": "high", "source": "signed 8-bit reciprocal match-pair validation across 190 rows"}

    # Explicit child names of high-evidence containers.
    if "dats" in ancestors and code == "ofsd":
        return {"target": "schedule date offset_dates", "confidence": "high", "source": "lgsh.dates and offset_dates list shape"}
    if "dats" in ancestors and code == "fxor":
        return {"target": "fixture_order", "confidence": "high", "source": "schema fixture_order enum and schedule-date context"}
    if code == "hidl" and ("fxds" in ancestors or "aldt" in ancestors):
        return {"target": "highest_division_level", "confidence": "high", "source": "advanced/fixture dates.xml and alternative-date field bounds"}
    if code == "lwdl" and ("fxds" in ancestors or "aldt" in ancestors):
        return {"target": "lowest_division_level", "confidence": "high", "source": "advanced/fixture dates.xml and alternative-date field bounds"}
    if "stvd" in ancestors and code == "spld":
        return {"target": "special_date", "confidence": "high", "enum": "spcd", "source": "special-TV context; values match schema enum spcd"}
    if "fxds" in ancestors and code == "spld":
        return {"target": "special_date enum", "confidence": "high", "enum": "spcd", "source": "advanced/fixture dates.xml#fxds.fixture_dates.special_date; all observed ids match schema enum spcd"}
    if "MtTv" in ancestors and code == "tvty":
        return {"target": "TV type enum", "confidence": "high", "enum": "tvts", "source": "All observed ids match schema enum tvts in the TV allocation context"}
    if "MtTv" in ancestors and code == "Per%":
        return {"target": "percentage share", "confidence": "medium", "source": "field spelling and 0–100 percentage domain"}
    if "MtTv" in ancestors and code == "sbsn":
        return {"target": "sub_stage_name reference", "confidence": "medium", "source": "stage-name id shape inside TV allocation rows"}

    rule = FIELD_RULES.get(str(code))
    if not rule:
        return None
    parents = rule.get("parents")
    if parents and not has_parent(ancestors, parents):
        return None
    # Do not treat generic cash semantics as prize money inside the TV-share set.
    if code in ("przm", "cash") and "MtTv" in ancestors:
        return None
    return {key: value for key, value in rule.items() if key not in ("parents",)}


def enum_ids(master: dict[str, Any], enum_name: str) -> set[int]:
    values = master.get("enums", {}).get(enum_name, {}).get("values", [])
    result: set[int] = set()
    for item in values:
        raw = item.get("enum_id")
        if raw is not None:
            try:
                result.add(int(raw))
            except (TypeError, ValueError):
                pass
    return result


def node_scalar_values(node: dict[str, Any]) -> list[Any]:
    values: list[Any] = []
    if "v" in node:
        values.append(node["v"])
    for item in node.get("items", []):
        if isinstance(item, dict) and "v" in item:
            values.append(item["v"])
    return values


def enum_validation(nodes: list[tuple[dict[str, Any], tuple[str, ...]]], master: dict[str, Any]) -> dict[str, Any]:
    checks = [
        ("strl_in_fixture_dates", "nstr", lambda code, anc: code == "strl" and "fxds" in anc),
        ("strl_in_offsets_and_rounds", "strl", lambda code, anc: code == "strl" and ("ofsd" in anc or "rnds" in anc)),
        ("subr", "subs", lambda code, anc: code == "subr"),
        ("tvmt", "tvmt", lambda code, anc: code == "tvmt" and ("tvds" in anc or "stvd" in anc)),
        ("tvty", "tvts", lambda code, anc: code == "tvty" and ("tvds" in anc or "stvd" in anc)),
        ("hdty", "spcd", lambda code, anc: code == "hdty"),
        ("spld", "spcd", lambda code, anc: code == "spld" and "stvd" in anc),
        ("sfty", "spcd", lambda code, anc: code == "sfty"),
        ("fxor", "fixture_order", lambda code, anc: code == "fxor"),
        ("sort", "srrl", lambda code, anc: code == "sort"),
    ]
    out: dict[str, Any] = {}
    for code, enum_name, predicate in checks:
        ids = enum_ids(master, enum_name)
        seen: collections.Counter[str] = collections.Counter()
        bad: list[dict[str, Any]] = []
        for node, ancestors in nodes:
            if not predicate(node.get("c"), ancestors):
                continue
            vals = node_scalar_values(node)
            if node.get("t") == "string" and "v" in node:
                # String labels such as sfty=boxing_day are validated by enum name.
                names = {x.get("enum") for x in master.get("enums", {}).get(enum_name, {}).get("values", [])}
                value = node["v"]
                ok = value in names
                seen["valid" if ok else "invalid"] += 1
                if not ok and len(bad) < 8:
                    bad.append({"value": value, "path": "/".join(ancestors)})
                continue
            for value in vals:
                try:
                    number = int(value)
                except (TypeError, ValueError):
                    seen["not_numeric"] += 1
                    continue
                if number in ids:
                    seen["valid"] += 1
                else:
                    seen["invalid"] += 1
                    if len(bad) < 8:
                        bad.append({"value": number, "path": "/".join(ancestors)})
        out[code] = {"schema_enum": enum_name, "enum_ids": len(ids), "counts": dict(seen), "examples_invalid": bad}

    # Bitfields are combinations of schema enum bits, not enum_id equality.
    for code, enum_name in (("mtrl", "mtrl"), ("drrl", "drls"), ("dtfl", "Dflg")):
        ids = enum_ids(master, enum_name)
        bit_ids = {value for value in ids if value > 0 and value & (value - 1) == 0}
        seen: collections.Counter[str] = collections.Counter()
        bad: list[dict[str, Any]] = []
        for node, ancestors in nodes:
            if node.get("c") != code or "v" not in node:
                continue
            try:
                value = int(node["v"])
            except (TypeError, ValueError):
                continue
            if value < 0:
                seen["negative"] += 1
                continue
            residual = value
            for bit in sorted(bit_ids, reverse=True):
                if residual & bit:
                    residual &= ~bit
            status = "zero" if value == 0 else "fully_decomposed" if residual == 0 else "residual"
            seen[status] += 1
            if residual and len(bad) < 8:
                bad.append({"value": value, "residual": residual, "path": "/".join(ancestors)})
        out[code] = {"schema_enum": enum_name, "single_bit_ids": sorted(bit_ids), "counts": dict(seen), "examples_residual": bad}
    return out


def exe_enum_crosscheck(
    nodes: list[tuple[dict[str, Any], tuple[str, ...]]],
    master: dict[str, Any],
    exe_extras: dict[str, Any],
    enum_name_for_check: str = "subs",
    field_code: str = "subr",
) -> dict[str, Any]:
    master_ids = enum_ids(master, enum_name_for_check)
    exe_ids: set[int] = set()
    for item in exe_extras.get(enum_name_for_check, {}).get("values", []):
        try:
            exe_ids.add(int(item.get("enum_id")))
        except (TypeError, ValueError):
            continue
    observed: list[int] = []
    for node, _ in nodes:
        if node.get("c") != field_code:
            continue
        for value in node_scalar_values(node):
            try:
                observed.append(int(value))
            except (TypeError, ValueError):
                continue
    return {
        "exe_report": "reports/editor_schema/EXE_ENUMS.md",
        "exe_table_json": str(EXE_ENUMS_PATH),
        "enum": enum_name_for_check,
        "observed_field_code": field_code,
        "master_enum_id_count": len(master_ids),
        "exe_rdata_enum_id_count": len(exe_ids),
        "master_equals_exe_id_set": master_ids == exe_ids,
        "master_only_ids": sorted(master_ids - exe_ids),
        "exe_only_ids": sorted(exe_ids - master_ids),
        "observed_occurrences": len(observed),
        "observed_values_in_master": sum(value in master_ids for value in observed),
        "observed_values_in_exe_table": sum(value in exe_ids for value in observed),
        "observed_values_outside_both": sorted({value for value in observed if value not in master_ids or value not in exe_ids})[:12],
    }


def cftp_validation(docs: list[dict[str, Any]]) -> dict[str, Any]:
    rows = 0
    reciprocal = 0
    complete = 0
    widths: collections.Counter[int] = collections.Counter()
    partial: list[dict[str, Any]] = []
    matrix_files: set[str] = set()
    for doc in docs:
        for node, ancestors in iter_fields(doc.get("root_fields", [])):
            if node.get("c") != "cftp":
                continue
            matrix_files.add(doc.get("file", ""))
            for row_index, row in enumerate(node.get("items", [])):
                fields = {x.get("c"): x.get("v") for x in row.get("f", [])
                          if isinstance(x.get("c"), str) and re.fullmatch(r"t\d{3}", x["c"])}
                width = len(fields)
                widths[width] += 1
                values: list[int | None] = []
                for i in range(1, width + 1):
                    raw = fields.get(f"t{i:03d}")
                    if raw is None:
                        values.append(None)
                    else:
                        n = int(raw)
                        values.append(n if n < 128 else n - 256)
                zeros = sum(v == 0 for v in values if v is not None)
                pairs_ok = len(values) == width and all(v is not None for v in values)
                if pairs_ok:
                    for i, value in enumerate(values, 1):
                        if value == 0:
                            continue
                        opponent = abs(int(value))
                        if opponent < 1 or opponent > width or opponent == i:
                            pairs_ok = False
                            break
                        other = values[opponent - 1]
                        if other is None or abs(other) != i or other * int(value) >= 0:
                            pairs_ok = False
                            break
                is_complete = pairs_ok and zeros == (width % 2)
                rows += 1
                if pairs_ok:
                    reciprocal += 1
                if is_complete:
                    complete += 1
                if not is_complete and len(partial) < 12:
                    partial.append({"file": doc.get("file"), "row": row_index, "width": width,
                                    "zero_slots": zeros, "signed_values": values})
    return {
        "files": len(matrix_files),
        "rows": rows,
        "reciprocal_pairing_consistent_rows": reciprocal,
        "complete_rounds_with_expected_bye_count": complete,
        "partial_or_unresolved_rows": rows - complete,
        "width_histogram": {str(k): v for k, v in sorted(widths.items())},
        "encoding": "u8 1..N = positive opponent slot; 220..255 decode as signed -36..-1 (two's complement); sign polarity distinguishes sides; 0 is a bye/empty slot",
        "invariant": "for each nonzero team slot i with value ±j, slot j contains ∓i",
        "examples_unresolved": partial,
    }


def weekday_from_date(year: int, month: int, day: int) -> int:
    # Preset weekday values are Sunday=1 ... Saturday=7.
    value = dt.date(year, month, day).weekday()  # Monday=0
    return ((value + 1) % 7) + 1


def date_validation(docs: list[dict[str, Any]]) -> dict[str, Any]:
    result: dict[str, collections.Counter[str]] = {
        "fxds": collections.Counter(), "dats": collections.Counter(),
    }
    examples: dict[str, list[dict[str, Any]]] = {"fxds": [], "dats": []}
    for doc in docs:
        for node, ancestors in iter_fields(doc.get("root_fields", [])):
            code = node.get("c")
            if code not in result or node.get("t") != "list":
                continue
            for item in node.get("items", []):
                fields = {x.get("c"): x.get("v") for x in item.get("f", []) if "v" in x}
                if not all(k in fields for k in ("year", "mont", "dyom", "dyow")):
                    continue
                try:
                    y, m, day, stored = (int(fields[k]) for k in ("year", "mont", "dyom", "dyow"))
                    actual = weekday_from_date(y, m, day)  # mont is one-based in concrete date records
                    result[code]["rows_with_full_date_and_weekday"] += 1
                    result[code]["weekday_match_month_1_based" if actual == stored else "weekday_mismatch_month_1_based"] += 1
                    if len(examples[code]) < 5 and actual != stored:
                        examples[code].append({"file": doc.get("file"), "date": [y, m, day], "stored_weekday": stored, "computed_weekday": actual})
                except (ValueError, TypeError, OverflowError):
                    result[code]["invalid_calendar_row"] += 1
    return {code: {"counts": dict(counter), "examples_mismatch": examples[code]} for code, counter in result.items()}


def field_value_stats(
    entries: list[tuple[dict[str, Any], str, str, tuple[str, ...]]],
    master: dict[str, Any],
    enum_name_for_field: str | None = None,
    bitfield_enum_for_field: str | None = None,
) -> dict[str, Any]:
    types: collections.Counter[str] = collections.Counter()
    statuses: collections.Counter[str] = collections.Counter()
    values: collections.Counter[str] = collections.Counter()
    ints: list[int] = []
    by_kind: dict[str, list[tuple[dict[str, Any], str]]] = collections.defaultdict(list)
    semantic_labels: collections.Counter[str] = collections.Counter()
    mappings: dict[tuple[str, str], dict[str, Any]] = {}
    for node, kind, file_name, ancestors in entries:
        types[str(node.get("t", "?"))] += 1
        status = field_status(node)
        statuses[status] += 1
        by_kind[kind].append((node, file_name))
        if node.get("_sem"):
            semantic_labels[str(node["_sem"])] += 1
        if "v" in node:
            val = node["v"]
            values[json.dumps(val, ensure_ascii=False, sort_keys=True)] += 1
            if isinstance(val, int) and not isinstance(val, bool):
                ints.append(val)
        if status == "unknown":
            mapping = field_mapping(node, ancestors)
            if mapping:
                key = (str(mapping.get("confidence", "medium")), str(mapping.get("target", "")))
                current = mappings.setdefault(key, {**mapping, "occurrences": 0})
                current["occurrences"] += 1

    value_distribution = [
        {"value": json.loads(key), "count": count}
        for key, count in sorted(values.items(), key=lambda item: (-item[1], item[0]))
    ]
    out: dict[str, Any] = {
        "occurrences": len(entries),
        "types": dict(types),
        "baseline_status": dict(statuses),
        "top_values": [{"value": json.loads(k), "count": n} for k, n in values.most_common(12)],
        "value_distribution": value_distribution,
        "semantic_labels": [{"label": k, "count": n} for k, n in semantic_labels.most_common(5)],
        "incremental_mappings": sorted(mappings.values(), key=lambda item: (-item["occurrences"], item["target"])),
        "occurrences_by_member_kind": dict(sorted(collections.Counter(kind for _, kind, _, _ in entries).items())),
        "by_member_kind": {},
    }
    if ints:
        out["integer_min_max"] = [min(ints), max(ints)]

    for kind, kind_entries in sorted(by_kind.items()):
        kind_values: collections.Counter[str] = collections.Counter()
        kind_types: collections.Counter[str] = collections.Counter()
        kind_status: collections.Counter[str] = collections.Counter()
        kind_ints: list[int] = []
        kind_files: set[str] = set()
        for node, file_name in kind_entries:
            kind_types[str(node.get("t", "?"))] += 1
            kind_status[field_status(node)] += 1
            kind_files.add(file_name)
            if "v" in node:
                value = node["v"]
                kind_values[json.dumps(value, ensure_ascii=False, sort_keys=True)] += 1
                if isinstance(value, int) and not isinstance(value, bool):
                    kind_ints.append(value)
        kind_stats: dict[str, Any] = {
            "occurrences": len(kind_entries),
            "member_count": len(kind_files),
            "types": dict(kind_types),
            "baseline_status": dict(kind_status),
            "top_values": [{"value": json.loads(k), "count": n} for k, n in kind_values.most_common(8)],
            "value_distribution": [
                {"value": json.loads(key), "count": count}
                for key, count in sorted(kind_values.items(), key=lambda item: (-item[1], item[0]))
            ],
        }
        if kind_ints:
            kind_stats["integer_min_max"] = [min(kind_ints), max(kind_ints)]
        out["by_member_kind"][kind] = kind_stats

    if enum_name_for_field:
        ids = enum_ids(master, enum_name_for_field)
        names = {item.get("enum") for item in master.get("enums", {}).get(enum_name_for_field, {}).get("values", []) if item.get("enum")}
        valid = 0
        invalid: list[Any] = []
        observed = 0
        for node, _, _, _ in entries:
            for value in node_scalar_values(node):
                observed += 1
                if isinstance(value, str):
                    ok = value in names
                else:
                    try:
                        ok = int(value) in ids
                    except (TypeError, ValueError):
                        ok = False
                if ok:
                    valid += 1
                elif len(invalid) < 8:
                    invalid.append(value)
        out["schema_enum_domain_hit"] = {
            "enum": enum_name_for_field,
            "observed_values": observed,
            "matched_values": valid,
            "unmatched_values": observed - valid,
            "unmatched_examples": invalid,
            "evidence": "exact schema enum_id/name overlap" if valid else "no observed enum-domain hit",
        }
    if bitfield_enum_for_field:
        enum_ids_for_bits = enum_ids(master, bitfield_enum_for_field)
        single_bits = {value for value in enum_ids_for_bits if value > 0 and value & (value - 1) == 0}
        counts: collections.Counter[str] = collections.Counter()
        residual_examples: list[dict[str, Any]] = []
        for node, _, _, ancestors in entries:
            for value in node_scalar_values(node):
                try:
                    number = int(value)
                except (TypeError, ValueError):
                    counts["not_numeric"] += 1
                    continue
                residual = number
                for bit in sorted(single_bits, reverse=True):
                    if residual & bit:
                        residual &= ~bit
                label = "zero" if number == 0 else "fully_decomposed" if residual == 0 else "residual"
                counts[label] += 1
                if residual and len(residual_examples) < 8:
                    residual_examples.append({"value": number, "residual": residual, "path": "/".join(ancestors)})
        out["schema_enum_bitfield_hit"] = {
            "enum": bitfield_enum_for_field,
            "single_bit_enum_ids": sorted(single_bits),
            "counts": dict(counts),
            "residual_examples": residual_examples,
            "evidence": "bitwise decomposition against schema enum_id single-bit flags",
        }
    return out


def schema_field_definition(master: dict[str, Any], reference: dict[str, str]) -> dict[str, Any]:
    group_path = reference["group"]
    normalized_path = group_path.replace("\\", "/").casefold()
    candidates = next((groups for key, groups in master.get("rule_groups", {}).items()
                      if key.replace("\\", "/").casefold() == normalized_path), [])
    group = next((item for item in candidates if item.get("id") == reference["group_id"]), None)
    if group is None:
        return {"group": group_path, "group_id": reference["group_id"], "found": False, "fields": []}

    def find_field(fields: list[dict[str, Any]], target: str) -> dict[str, Any] | None:
        for item in fields:
            if item.get("field") == target:
                return item
            for key in ("list_item_fields", "fields"):
                found = find_field(item.get(key, []), target)
                if found:
                    return found
        return None

    target_field = find_field(group.get("fields", []), reference["field"])
    if target_field is None:
        return {"group": group_path, "group_id": reference["group_id"], "found": True,
                "target_field": reference["field"], "target_found": False, "fields": []}

    flattened: list[dict[str, Any]] = []

    def flatten(item: dict[str, Any], prefix: str) -> None:
        name = str(item.get("field", "?"))
        path = f"{prefix}.{name}" if prefix else name
        flattened.append({
            "path": path,
            "field": name,
            "name": item.get("name"),
            "type": item.get("type"),
            "enum_ref": item.get("enum_ref"),
        })
        for key in ("list_item_fields", "fields"):
            for child in item.get(key, []):
                flatten(child, path)

    flatten(target_field, "")
    return {
        "group": group_path,
        "group_id": reference["group_id"],
        "found": True,
        "target_field": reference["field"],
        "target_found": True,
        "fields": flattened,
        "field_count_including_target": len(flattened),
    }


def container_stats(docs: list[dict[str, Any]], master: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    corpus_kind_counts = collections.Counter(member_kind(doc) for doc in docs)
    for code, info in CONTAINER_INFO.items():
        nodes: list[tuple[dict[str, Any], tuple[str, ...], str, str]] = []
        child_entries: dict[str, list[tuple[dict[str, Any], str, str, tuple[str, ...]]]] = collections.defaultdict(list)
        parent_paths: collections.Counter[str] = collections.Counter()
        files: set[str] = set()
        files_by_kind: dict[str, set[str]] = collections.defaultdict(set)
        occurrences_by_kind: collections.Counter[str] = collections.Counter()
        for doc in docs:
            kind = member_kind(doc)
            for node, ancestors in iter_fields(doc.get("root_fields", [])):
                if node.get("c") != code:
                    continue
                file_name = doc.get("file", "")
                nodes.append((node, ancestors, file_name, kind))
                files.add(file_name)
                files_by_kind[kind].add(file_name)
                occurrences_by_kind[kind] += 1
                parent_paths["/".join(ancestors[-6:]) or "<root>"] += 1
                items = node.get("items", []) if node.get("t") == "list" else [node]
                child_ancestors = ancestors + (code,)
                for item in items:
                    for child in item.get("f", []):
                        if isinstance(child, dict) and child.get("c"):
                            child_entries[child["c"]].append((child, kind, file_name, child_ancestors))
        type_counts = collections.Counter(node.get("t", "?") for node, _, _, _ in nodes)
        sizes = collections.Counter(node.get("n", len(node.get("items", []))) for node, _, _, _ in nodes if node.get("t") == "list")
        fields: dict[str, Any] = {}
        for child_code, entries in sorted(child_entries.items(), key=lambda pair: (-len(pair[1]), pair[0])):
            enum_name_for_field = CONTAINER_FIELD_ENUMS.get(code, {}).get(child_code)
            bitfield_enum_for_field = CONTAINER_FIELD_BIT_ENUMS.get(code, {}).get(child_code)
            fields[child_code] = field_value_stats(entries, master, enum_name_for_field, bitfield_enum_for_field)
        per_kind = {}
        for kind in sorted(set(corpus_kind_counts) | set(occurrences_by_kind)):
            member_total = corpus_kind_counts[kind]
            members_with = len(files_by_kind.get(kind, set()))
            per_kind[kind] = {
                "corpus_members": member_total,
                "members_with_container": members_with,
                "member_prevalence": members_with / member_total if member_total else 0.0,
                "container_occurrences": occurrences_by_kind[kind],
            }
        schema_reference = SCHEMA_FIELD_REFERENCES.get(code)
        out[code] = {
            **info,
            "schema_definition": schema_field_definition(master, schema_reference) if schema_reference else {
                "found": False, "note": "no direct master.json rule-group field target established"},
            "field_occurrences": len(nodes),
            "member_count": len(files),
            "node_types": dict(type_counts),
            "list_item_count_distribution": {str(k): v for k, v in sorted(sizes.items())},
            "parent_paths": dict(parent_paths.most_common(12)),
            "member_kind_correlation": per_kind,
            "immediate_child_fields": fields,
        }
    return out


def enum_name(master: dict[str, Any], enum: str, value: Any) -> str | None:
    for item in master.get("enums", {}).get(enum, {}).get("values", []):
        try:
            if item.get("enum_id") is not None and int(item["enum_id"]) == int(value):
                return item.get("enum") or item.get("name")
        except (TypeError, ValueError):
            if item.get("enum") == value:
                return item.get("enum") or item.get("name")
    return None


def value_of(fields: dict[str, dict[str, Any]], code: str) -> Any:
    return fields.get(code, {}).get("v")


def fmt_time(value: Any) -> str | None:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return None
    if number < 0 or number > 2359:
        return None
    return f"{number // 100:02d}:{number % 100:02d}"


def format_template_date(fields: dict[str, dict[str, Any]], time_code: str = "time") -> dict[str, Any] | None:
    try:
        year = int(value_of(fields, "year"))
        month = int(value_of(fields, "mont"))
        day = int(value_of(fields, "dyom"))
        dow = int(value_of(fields, "dyow")) if "dyow" in fields else None
        date = dt.date(year, month, day)
    except (TypeError, ValueError, OverflowError):
        return None
    return {
        "template_date": date.isoformat(),
        "weekday": DAY_NAMES.get(dow) if dow is not None else DAY_NAMES.get(weekday_from_date(year, month, day)),
        "stored_weekday": dow,
        "time": fmt_time(value_of(fields, time_code)),
        "stage_main_id": value_of(fields, "mnsn"),
        "stage_sub_id": value_of(fields, "sbsn"),
    }


def list_field_nodes(doc: dict[str, Any], code: str, required_ancestor: str | None = None) -> list[tuple[dict[str, Any], tuple[str, ...]]]:
    result = []
    for node, ancestors in iter_fields(doc.get("root_fields", [])):
        if node.get("c") == code and (required_ancestor is None or required_ancestor in ancestors):
            result.append((node, ancestors))
    return result


def european_timeline(doc: dict[str, Any]) -> dict[str, Any]:
    date_sets: list[dict[str, Any]] = []
    for container, _ in list_field_nodes(doc, "AfxD"):
        if container.get("t") != "list":
            continue
        for set_index, item in enumerate(container.get("items", [])):
            fields = {x.get("c"): x for x in item.get("f", [])}
            fxds = fields.get("fxds", {})
            dates: list[dict[str, Any]] = []
            for row_index, row_node in enumerate(fxds.get("items", [])):
                row_fields = {x.get("c"): x for x in row_node.get("f", [])}
                row = format_template_date(row_fields)
                if row:
                    row["index"] = row_index
                    dates.append(row)
            dates.sort(key=lambda x: x["template_date"])
            date_sets.append({
                "set_index": set_index,
                "start_year": value_of(fields, "styr"),
                "end_year": value_of(fields, "enyr"),
                "base_year": value_of(fields, "bsyr"),
                "base_year_interval": value_of(fields, "bsyi"),
                "fixture_date_rows": dates,
            })

    draws: list[dict[str, Any]] = []
    for stages_node, _ in list_field_nodes(doc, "stgs"):
        if stages_node.get("t") != "list":
            continue
        for stage_index, stage in enumerate(stages_node.get("items", [])):
            stage_fields = {x.get("c"): x for x in stage.get("f", [])}
            stage_id = stage_fields.get("id", {}).get("tag")
            rounds = stage_fields.get("rnds", {}).get("items", [])
            for round_index, round_node in enumerate(rounds):
                round_fields = {x.get("c"): x for x in round_node.get("f", [])}
                draw_node = round_fields.get("drdt")
                if not draw_node:
                    continue
                fields = {x.get("c"): x for x in draw_node.get("f", [])}
                row = format_template_date(fields)
                if row and all((fields.get(k) or {}).get("v") is not None for k in ("dyom", "mont", "year")):
                    row["context"] = f"stage[{stage_index}]/{stage_id or '?'} round[{round_index}]"
                    draws.append(row)
    return {"fixture_date_sets": date_sets, "draw_dates": draws}


def fa_cup_round_timeline(doc: dict[str, Any]) -> dict[str, Any]:
    rounds_out: list[dict[str, Any]] = []
    for stage_index, (stage_node, _) in enumerate(list_field_nodes(doc, "stgs")):
        if stage_node.get("t") != "list":
            continue
        for stage in stage_node.get("items", []):
            stage_fields = {x.get("c"): x for x in stage.get("f", [])}
            stage_id = stage_fields.get("id", {}).get("tag")
            for round_index, round_node in enumerate(stage_fields.get("rnds", {}).get("items", [])):
                fields = {x.get("c"): x for x in round_node.get("f", [])}
                draw_node = fields.get("drdt", {})
                draw_fields = {x.get("c"): x for x in draw_node.get("f", [])}
                draw_date = format_template_date(draw_fields)
                dat2_fields = {x.get("c"): x for x in fields.get("dat2", {}).get("f", [])}
                nested_offsets = []
                for offset_node in dat2_fields.get("ofsd", {}).get("items", []):
                    offset_fields = {x.get("c"): x for x in offset_node.get("f", [])}
                    nested_offsets.append({
                        "day_offset": value_of(offset_fields, "dyof"),
                        "time": fmt_time(value_of(offset_fields, "time")),
                        "number_matches": value_of(offset_fields, "nmmt"),
                    })
                date_fields = {x.get("c"): x for x in fields.get("date", {}).get("f", [])}
                rounds_out.append({
                    "round_number": round_index + 1,
                    "stage": stage_id,
                    "number_teams": value_of(fields, "ntms"),
                    "number_matches": value_of(fields, "nmmt"),
                    "draw_calendar_date": draw_date,
                    "draw_reference_pvrn": value_of(draw_fields, "pvrn"),
                    "draw_day_offset": value_of(draw_fields, "dyof"),
                    "draw_weekday_id": value_of(draw_fields, "dyow"),
                    "draw_time": fmt_time(value_of(draw_fields, "time")),
                    "fixture_day_offset": value_of(dat2_fields, "dyof"),
                    "fixture_time": fmt_time(value_of(dat2_fields, "time")),
                    "fixture_nested_offsets": nested_offsets,
                    "date_main_stage_reference": value_of(date_fields, "mnsn"),
                    "date_sub_stage_reference": value_of(date_fields, "sbsn"),
                    "date_match_rules_bits": value_of(date_fields, "mtrl"),
                })
    fixture_offsets = collections.Counter(str(row["fixture_day_offset"]) for row in rounds_out if row["fixture_day_offset"] is not None)
    draw_offsets = collections.Counter(str(row["draw_day_offset"]) for row in rounds_out if row["draw_day_offset"] is not None)
    return {
        "rounds": rounds_out,
        "fixture_day_offset_distribution": dict(sorted(fixture_offsets.items())),
        "draw_day_offset_distribution": dict(sorted(draw_offsets.items())),
        "interpretation_note": "dyof is an offset rule, not an absolute date; pvrn is retained as a raw anchor/reference because its exact expansion to calendar dates is not established here.",
    }


def premier_timeline(doc: dict[str, Any], master: dict[str, Any]) -> dict[str, Any]:
    schedule_items: list[dict[str, Any]] = []
    for node, ancestors in list_field_nodes(doc, "dats", "sche"):
        if node.get("t") != "list":
            continue
        for index, item in enumerate(node.get("items", [])):
            fields = {x.get("c"): x for x in item.get("f", [])}
            row = format_template_date(fields)
            if row:
                row["index"] = index
                schedule_items.append(row)
    schedule_items.sort(key=lambda x: x["template_date"])

    match_days: list[dict[str, Any]] = []
    for node, ancestors in list_field_nodes(doc, "mtdy", "sche"):
        if node.get("t") != "list":
            continue
        for item in node.get("items", []):
            fields = {x.get("c"): x for x in item.get("f", [])}
            day = value_of(fields, "dyow")
            match_days.append({"day": DAY_NAMES.get(int(day)) if day is not None else None, "day_id": day,
                               "time": fmt_time(value_of(fields, "time"))})

    tv_rules: list[dict[str, Any]] = []
    for node, ancestors in list_field_nodes(doc, "tvds", "sche"):
        if node.get("t") != "list":
            continue
        for item in node.get("items", []):
            fields = {x.get("c"): x for x in item.get("f", [])}
            tv_type = value_of(fields, "tvty")
            matches_type = value_of(fields, "tvmt")
            tv_rules.append({
                "matches": value_of(fields, "nmmt"),
                "original_day": DAY_NAMES.get(int(value_of(fields, "dyow"))) if value_of(fields, "dyow") is not None else None,
                "new_day": DAY_NAMES.get(int(value_of(fields, "ndow"))) if value_of(fields, "ndow") is not None else None,
                "new_time": fmt_time(value_of(fields, "ntim")),
                "tv_type": enum_name(master, "tvts", tv_type) if tv_type is not None else None,
                "matches_type": enum_name(master, "tvmt", matches_type) if matches_type is not None else None,
                "first_date_index": value_of(fields, "fsdi"),
                "last_date_index": value_of(fields, "lsdi"),
            })

    special_tv: list[dict[str, Any]] = []
    for node, ancestors in list_field_nodes(doc, "stvd", "sche"):
        if node.get("t") != "list":
            continue
        for item in node.get("items", []):
            fields = {x.get("c"): x for x in item.get("f", [])}
            special = value_of(fields, "spld")
            special_tv.append({
                "special_date_id": special,
                "special_date": enum_name(master, "spcd", special) if special is not None else None,
                "day_to_avoid": DAY_NAMES.get(int(value_of(fields, "dyad"))) if value_of(fields, "dyad") is not None else None,
                "matches": value_of(fields, "nmmt"),
                "time": fmt_time(value_of(fields, "ntim")),
            })
    return {"fixed_schedule_dates": schedule_items, "weekly_match_days": match_days,
            "television_moves": tv_rules, "special_television_dates": special_tv}


def enum_validation_for_values(master: dict[str, Any], enum: str, values: list[Any]) -> dict[str, Any]:
    ids = enum_ids(master, enum)
    names = {x.get("enum") for x in master.get("enums", {}).get(enum, {}).get("values", [])}
    valid = 0
    invalid: list[Any] = []
    for value in values:
        ok = value in names if isinstance(value, str) else False
        if not ok:
            try:
                ok = int(value) in ids
            except (TypeError, ValueError):
                ok = False
        if ok:
            valid += 1
        elif len(invalid) < 12:
            invalid.append(value)
    return {"enum": enum, "valid": valid, "invalid": len(values) - valid, "invalid_examples": invalid}


def analyze(args: argparse.Namespace) -> dict[str, Any]:
    sem_dir = args.input_dir
    index = read_json(args.index)
    master = read_json(args.schema)
    exe_extras = read_json(EXE_ENUMS_PATH) if EXE_ENUMS_PATH.exists() else {}
    docs: list[dict[str, Any]] = []
    for path in sorted(sem_dir.glob("*.json")):
        if path.name == args.index.name or path.name == "presets_semantics_index.json" or path.name.startswith("fixtures_"):
            continue
        try:
            doc = read_json(path)
        except (OSError, json.JSONDecodeError):
            continue
        if doc.get("fully_consumed") and doc.get("root_fields") is not None:
            docs.append(doc)

    index_members = [x for x in index.get("members", []) if x.get("status") == "decoded"]
    totals = collections.Counter()
    member_schema_ratios: list[float] = []
    for item in index_members:
        for key in ("schema_mapped_occurrences", "inferred_occurrences", "tag_field_occurrences", "schema_unknown_occurrences", "field_code_occurrences"):
            totals[key] += int(item.get(key, 0))
        denominator = int(item.get("schema_mapped_occurrences", 0)) + int(item.get("schema_unknown_occurrences", 0))
        if denominator:
            member_schema_ratios.append(int(item.get("schema_mapped_occurrences", 0)) / denominator)

    occurrence_rules: collections.Counter[tuple[str, str]] = collections.Counter()
    mapping_examples: dict[tuple[str, str], list[dict[str, Any]]] = collections.defaultdict(list)
    high_new_by_file: collections.Counter[str] = collections.Counter()
    all_fields: list[tuple[dict[str, Any], tuple[str, ...]]] = []
    owner_counts: dict[str, collections.Counter[str]] = {k: collections.Counter() for k in CONTAINER_INFO}
    for doc in docs:
        for node, ancestors in iter_fields(doc.get("root_fields", [])):
            if not isinstance(node.get("c"), str):
                continue
            all_fields.append((node, ancestors))
            status = field_status(node)
            if node.get("c") in owner_counts:
                owner_counts[node["c"]][status] += 1
            if status != "unknown":
                continue
            mapped = field_mapping(node, ancestors)
            if mapped:
                confidence = mapped.get("confidence", "medium")
                occurrence_rules[(confidence, str(node.get("c")))] += 1
                if confidence == "high":
                    high_new_by_file[doc.get("file", "")] += 1
                if len(mapping_examples[(confidence, str(node.get("c")))]) < 3:
                    mapping_examples[(confidence, str(node.get("c")))].append({
                        "file": doc.get("file"), "path": "/".join(ancestors + (str(node.get("c")),)),
                        "value": node.get("v", f"<{node.get('t')}>")})

    new_high = sum(count for (confidence, _), count in occurrence_rules.items() if confidence == "high")
    new_medium = sum(count for (confidence, _), count in occurrence_rules.items() if confidence == "medium")
    base_denominator = totals["schema_mapped_occurrences"] + totals["schema_unknown_occurrences"]
    base_mapped = totals["schema_mapped_occurrences"]
    before_pct = base_mapped / base_denominator if base_denominator else 0.0
    after_high_pct = (base_mapped + new_high) / base_denominator if base_denominator else 0.0
    after_all_pct = (base_mapped + new_high + new_medium) / base_denominator if base_denominator else 0.0

    rules_out: dict[str, Any] = {}
    for (confidence, code), count in sorted(occurrence_rules.items(), key=lambda pair: (-pair[1], pair[0])):
        examples = mapping_examples[(confidence, code)]
        representative: dict[str, Any] = {}
        for node, ancestors in all_fields:
            if node.get("c") == code and field_status(node) == "unknown":
                candidate = field_mapping(node, ancestors)
                if candidate and candidate.get("confidence", "medium") == confidence:
                    representative = candidate
                    break
        rules_out.setdefault(code, {})[confidence] = {
            **representative, "newly_mapped_occurrences": count, "examples": examples,
        }

    tree_status_counts = collections.Counter(field_status(node) for node, _ in all_fields)
    kind_mode_checks: collections.Counter[str] = collections.Counter()
    kind_mode_examples: list[dict[str, Any]] = []
    for doc in docs:
        root_kind = next((node.get("v") for node in doc.get("root_fields", [])
                          if isinstance(node, dict) and node.get("c") == "ftye"), None)
        declared_mode = doc.get("mode")
        if root_kind is None or declared_mode is None:
            kind_mode_checks["missing"] += 1
        elif str(root_kind) == str(declared_mode):
            kind_mode_checks["match"] += 1
        else:
            kind_mode_checks["mismatch"] += 1
            if len(kind_mode_examples) < 8:
                kind_mode_examples.append({"file": doc.get("file"), "ftye": root_kind, "mode": declared_mode})
    enum_checks = enum_validation(all_fields, master)
    # Domain check for cftp is independent of the semantic mapping rules.
    matrix_check = cftp_validation(docs)
    date_checks = date_validation(docs)
    container_details = container_stats(docs, master)
    for code, info in container_details.items():
        info["baseline_field_status"] = dict(owner_counts[code])

    timelines: dict[str, Any] = {}
    eu_name = "comp_eur_champions_cup_2024_1442.dbc"
    prem_name = "comp_eng_prem_1435.dbc"
    fa_name = "comp_eng_fa_cup_1436.dbc"
    eu_doc = next((x for x in docs if x.get("file") == eu_name), None)
    prem_doc = next((x for x in docs if x.get("file") == prem_name), None)
    fa_doc = next((x for x in docs if x.get("file") == fa_name), None)
    if eu_doc:
        timelines["champions_league_2024_template"] = european_timeline(eu_doc)
    if prem_doc:
        timelines["english_premier_league_template"] = premier_timeline(prem_doc, master)
    if fa_doc:
        timelines["fa_cup_round_offsets"] = fa_cup_round_timeline(fa_doc)

    enum_checks["date_flags_domain"] = enum_checks.get("dtfl", {})
    enum_checks["fixture_dates_stadium_domain"] = enum_checks.get("strl_in_fixture_dates", {})
    # This check reports how much of the previously printed 43.9% average is
    # reproduced by the occurrence-weighted definition used by the old index.
    old_mean = float(index.get("summary", {}).get("schema_coverage_mean", 0.0))
    occurrence_weighted = before_pct
    result = {
        "source": {
            "semantics_directory": str(sem_dir),
            "schema": str(args.schema),
            "exe_enum_extras": str(EXE_ENUMS_PATH) if exe_extras else None,
            "schema_enum_tables": len(master.get("enums", {})),
            "schema_field_codes": len(master.get("field_codes", {})),
            "member_kind_definition": "root ftye, matching the decoded DBC mode byte",
            "member_kind_distribution": dict(sorted(collections.Counter(member_kind(doc) for doc in docs).items())),
            "decoded_members": len(docs),
            "index_decoded_members": len(index_members),
            "field_occurrences": totals["field_code_occurrences"],
            "field_occurrences_from_tree": len(all_fields),
            "tree_field_status_counts": dict(tree_status_counts),
            "ftye_mode_consistency": {"counts": dict(kind_mode_checks), "mismatch_examples": kind_mode_examples},
            "fully_consumed_members": sum(bool(d.get("fully_consumed")) for d in docs),
        },
        "coverage": {
            "definition": "schema_mapped / (schema_mapped + schema_unknown); inferred-code and record-tag occurrences are reported separately and excluded, matching the prior per-member schema_coverage denominator.",
            "schema_mapped_occurrences_before": base_mapped,
            "schema_unknown_occurrences_before": totals["schema_unknown_occurrences"],
            "inferred_occurrences_excluded": totals["inferred_occurrences"],
            "record_tag_occurrences_excluded": totals["tag_field_occurrences"],
            "denominator": base_denominator,
            "old_index_member_mean_schema_coverage": old_mean,
            "old_index_member_mean_percent": round(old_mean * 100, 2),
            "occurrence_weighted_before": occurrence_weighted,
            "occurrence_weighted_before_percent": round(occurrence_weighted * 100, 2),
            "new_high_confidence_occurrences": new_high,
            "new_medium_confidence_occurrences": new_medium,
            "occurrence_weighted_after_high_only": after_high_pct,
            "occurrence_weighted_after_high_only_percent": round(after_high_pct * 100, 2),
            "occurrence_weighted_after_high_and_medium": after_all_pct,
            "occurrence_weighted_after_high_and_medium_percent": round(after_all_pct * 100, 2),
            "unknown_occurrences_after_high_only": totals["schema_unknown_occurrences"] - new_high,
            "unknown_occurrences_after_all": totals["schema_unknown_occurrences"] - new_high - new_medium,
            "mean_per_member_after_high_only_percent": round(100 * statistics.mean(
                (int(x.get("schema_mapped_occurrences", 0)) + high_new_by_file[x.get("file", "")]) /
                max(1, int(x.get("schema_mapped_occurrences", 0)) + int(x.get("schema_unknown_occurrences", 0)))
                for x in index_members if int(x.get("schema_mapped_occurrences", 0)) + int(x.get("schema_unknown_occurrences", 0))
            ), 2) if index_members else 0.0,
            "old_index_mean_reproduced_from_schema_unknown_denominators": round(statistics.mean(member_schema_ratios), 6) if member_schema_ratios else 0.0,
        },
        "container_mappings": container_details,
        "new_field_mappings_by_code": rules_out,
        "validation": {
            "index_tree_consistency": {
                "field_occurrences_match": len(all_fields) == totals["field_code_occurrences"],
                "index_field_occurrences": totals["field_code_occurrences"],
                "tree_field_occurrences": len(all_fields),
                "index_status_counts": {
                    "schema": totals["schema_mapped_occurrences"],
                    "inferred": totals["inferred_occurrences"],
                    "tag": totals["tag_field_occurrences"],
                    "unknown": totals["schema_unknown_occurrences"],
                },
                "tree_status_counts": dict(tree_status_counts),
            },
            "cftp_signed_opponent_matrix": matrix_check,
            "exe_enum_crosscheck": exe_enum_crosscheck(all_fields, master, exe_extras),
            "calendar_month_weekday": date_checks,
            "enum_value_domains": enum_checks,
        },
        "timelines": timelines,
        "notes": [
            "reports/editor_schema/EXE_ENUMS.md and enum_extras.json were consulted; the recovered editor.exe .rdata subs table independently corroborates the master.json subs enum. Rule-group fields and standard enums are read from master.json.",
            "For concrete date records using mont, month is 1-based: every fully specified fxds/dats row with a weekday is checked against that interpretation. Season-window stmn/enmn is a separate field convention and is not generalized from mont.",
            "The cftp signed-byte validation identifies opponent pairing and side polarity; it does not establish which sign means home, nor does it prove an editor XML serialization target.",
            "AfxD and MtTv remain medium-confidence interpretations; unknown fields and unmapped occurrences are retained in the output statistics.",
        ],
    }
    return result


def md_table(items: list[tuple[str, int]], headers: tuple[str, str] = ("Field", "Occurrences")) -> str:
    rows = [f"| {headers[0]} | {headers[1]} |", "|---|---:|"]
    rows.extend(f"| `{key}` | {value} |" for key, value in items)
    return "\n".join(rows)


def render_timeline_md(result: dict[str, Any]) -> str:
    lines: list[str] = []
    eu = result.get("timelines", {}).get("champions_league_2024_template")
    if eu:
        lines += ["## 欧冠：2024 预设的日期时间线", "", "以下是官方预设中 `AfxD/fxds` 与抽签记录的基年模板值；`year=2000/2001` 是字段流的模板年份，不应直接误读为现实 2024 赛历。具体日期节点以 `mont` 1-based 解析，星期与编码值核验一致。", ""]
        draws = eu.get("draw_dates", [])
        if draws:
            lines.append("**抽签（drdt）**")
            for item in draws:
                date = item.get("template_date", "date unavailable")
                day = item.get("weekday") or "?"
                time = f" {item['time']}" if item.get("time") else ""
                lines.append(f"- {date} ({day}){time} — `{item.get('context', '')}`")
            lines.append("")
        date_sets = eu.get("fixture_date_sets", [])
        total_dates = sum(len(item.get("fixture_date_rows", [])) for item in date_sets)
        lines.append(f"**比赛日期定义（AfxD/fxds：{len(date_sets)} 个年份条件集、{total_dates} 个带年月日的条目）**")
        for date_set in date_sets:
            bounds = f"start={date_set.get('start_year')}, end={date_set.get('end_year')}"
            if date_set.get("base_year") is not None:
                bounds += f", base={date_set['base_year']}"
            if date_set.get("base_year_interval") is not None:
                bounds += f", interval={date_set['base_year_interval']}"
            lines.append(f"- **Set {date_set['set_index']}** ({bounds}; {len(date_set.get('fixture_date_rows', []))} dates)")
            groups: dict[str, list[str]] = collections.defaultdict(list)
            for item in date_set.get("fixture_date_rows", []):
                date = dt.date.fromisoformat(item["template_date"])
                label = f"{date.year}-{date.month:02d}"
                text = f"{date.day:02d} {MONTH_NAMES[date.month]} {item.get('weekday') or '?'}"
                if item.get("time"):
                    text += f" {item['time']}"
                key = []
                if item.get("stage_main_id") is not None:
                    key.append(f"mnsn={item['stage_main_id']}")
                if item.get("stage_sub_id") is not None:
                    key.append(f"sbsn={item['stage_sub_id']}")
                if key:
                    text += " [" + ", ".join(key) + "]"
                groups[label].append(text)
            for month, entries in sorted(groups.items()):
                lines.append(f"  - **{month}:** " + "; ".join(entries))
        lines.append("")

    prem = result.get("timelines", {}).get("english_premier_league_template")
    if prem:
        lines += ["## 英超：赛季日程时间线", "", "`dats` 的日历日期与 `fxds` 中的比赛日期均是模板年月日（2000/2001 基年），不是目标赛季的绝对年份。周日=1…周六=7；具体日期的 `mont` 经 9,671 个完整日期+星期样本验证为 1-based。", ""]
        weekly = prem.get("weekly_match_days", [])
        if weekly:
            lines.append("**常规比赛日（sche/mtdy）**")
            lines.extend(f"- {x.get('day') or '?'}" + (f" {x['time']}" if x.get("time") else "") for x in weekly)
            lines.append("")
        fixed = prem.get("fixed_schedule_dates", [])
        lines.append("**固定/特殊比赛日期（sche/dats，有完整年月日者）**")
        for item in fixed:
            time = f" {item['time']}" if item.get("time") else ""
            lines.append(f"- {item['template_date']} ({item.get('weekday') or '?'}){time}")
        lines.append("")
        lines.append("**电视调度（sche/tvds，按预设行序）**")
        for item in prem.get("television_moves", []):
            label = f"{item.get('matches', '?')} 场 {item.get('original_day') or '?'}→{item.get('new_day') or '?'}"
            if item.get("new_time"):
                label += f" {item['new_time']}"
            if item.get("tv_type"):
                label += f" / {item['tv_type']}"
            if item.get("matches_type"):
                label += f" / {item['matches_type']}"
            lines.append(f"- {label}")
        lines.append("")
        special = prem.get("special_television_dates", [])
        if special:
            lines.append("**特殊节日电视调度（sche/stvd）**")
            for item in special:
                label = item.get("special_date") or f"spcd={item.get('special_date_id')}"
                label += f"：避开 {item.get('day_to_avoid') or '?'}，{item.get('matches', '?')} 场"
                if item.get("time"):
                    label += f"，{item['time']}"
                lines.append(f"- {label}")
            lines.append("")
    return "\n".join(lines).rstrip()


def render_markdown(result: dict[str, Any]) -> str:
    cov = result["coverage"]
    container_rows = sorted(
        ((code, int(info.get("field_occurrences", 0))) for code, info in result["container_mappings"].items()),
        key=lambda item: (-item[1], item[0]),
    )
    high_containers = sum(info.get("confidence") == "high" for info in result["container_mappings"].values())
    kind_counts = result["source"].get("member_kind_distribution", {})
    kind_text = ", ".join(f"ftye={kind}: {count}" for kind, count in kind_counts.items())
    lines = [
        "# FM24 comp preset 字段映射增量（V2）", "",
        "## 结论与口径", "",
        f"- 解码语料：{result['source']['decoded_members']} 个 fully-consumed 成员；字段 occurrence {result['source']['field_occurrences']:,}（索引与 decoded-tree 计数一致：{result['source']['field_occurrences_from_tree']:,}）。master.json 有 {result['source']['schema_enum_tables']} 张枚举表、{result['source']['schema_field_codes']} 个字段码；成员 kind 用根 `ftye`（与 DBC mode 相同）统计：{kind_text}。",
        f"- 旧索引 headline 的 `{cov['old_index_member_mean_percent']:.2f}%` 是每个成员 `schema_coverage` 的算术平均；按 occurrence 加权，映射前为 `{cov['occurrence_weighted_before_percent']:.2f}%`（{cov['schema_mapped_occurrences_before']:,}/{cov['denominator']:,}）。",
        f"- 仅计高置信新增规则，覆盖率为 **{cov['occurrence_weighted_after_high_only_percent']:.2f}%**；加上中置信映射为 {cov['occurrence_weighted_after_high_and_medium_percent']:.2f}%。高置信新增 {cov['new_high_confidence_occurrences']:,} 个，残余 unknown {cov['unknown_occurrences_after_high_only']:,} 个。",
        f"- {high_containers} 个目标容器达到高置信（验收阈值≥5）。分母沿用旧 `schema_coverage`：`schema-known / (schema-known + schema-unknown)`；原有 inferred/tag occurrence 分开报告，不计入分子/分母。",
        "", "## 容器扫描（按出现次数降序）", "", md_table(container_rows, ("容器码", "容器节点 occurrence")), "",
        "| 容器 | 容器 occurrence | 成员数 | 子字段码数 | 语义假设/目标 | 置信度/证据强度 | 主要证据 |", "|---|---:|---:|---:|---|---|---|",
    ]
    for code, info in sorted(result["container_mappings"].items(), key=lambda item: (-item[1].get("field_occurrences", 0), item[0])):
        evidence = " ".join(info.get("evidence", [])).replace("|", "\\|")
        schema_def = info.get("schema_definition", {})
        if schema_def.get("target_found"):
            schema_evidence = f"master.json {schema_def['group']}#{schema_def['group_id']}.{schema_def['target_field']}：{schema_def['field_count_including_target']} 个字段定义"
            evidence = (schema_evidence + "; " + evidence).replace("|", "\\|")
        lines.append(f"| `{code}` | {info['field_occurrences']} | {info['member_count']} | {len(info.get('immediate_child_fields', {}))} | {info['meaning']} / `{info['target']}` | {info['confidence']} — {info.get('evidence_strength', '未分级')} | {evidence} |")
    lines += ["", "### 子字段语义、值域及 kind 相关性", "", "每个字段行展示基线状态、推断/映射假设、值域/类型和按 `ftye` 分层的 occurrence；完整值频次（含每种 kind）保存在 JSON 的 `value_distribution`。", ""]
    for code, info in sorted(result["container_mappings"].items(), key=lambda item: (-item[1].get("field_occurrences", 0), item[0])):
        fields = info.get("immediate_child_fields", {})
        top = sorted(fields.items(), key=lambda pair: (-pair[1]["occurrences"], pair[0]))
        lines += [f"**`{code}`**（{info.get('member_count', 0)} 个成员；按 kind 的容器出现率见 JSON）", "", "| 子字段 | 次数 | 基线状态 | 语义假设/映射 | 值域/类型 | occurrence / kind |", "|---|---:|---|---|---|---|"]
        for child, stats in top:
            status = ", ".join(f"{k}:{v}" for k, v in sorted(stats.get("baseline_status", {}).items()))
            mappings = stats.get("incremental_mappings", [])
            if mappings:
                hypothesis = "; ".join(f"{m.get('target')} ({m.get('confidence')})" for m in mappings[:2])
                evidence = mappings[0].get("source", "")
            elif stats.get("semantic_labels"):
                hypothesis = "; ".join(x["label"] for x in stats["semantic_labels"][:2])
                evidence = "已有解码注释"
            else:
                hypothesis, evidence = "unknown（保留）", "无直接字段/值域证据"
            enum_hit = stats.get("schema_enum_domain_hit")
            bitfield_hit = stats.get("schema_enum_bitfield_hit")
            if enum_hit and enum_hit.get("observed_values"):
                evidence = f"enum {enum_hit['enum']} 命中 {enum_hit['matched_values']}/{enum_hit['observed_values']}"
            elif bitfield_hit:
                counts = bitfield_hit.get("counts", {})
                evidence = f"enum {bitfield_hit['enum']} 位分解：{counts.get('fully_decomposed', 0)} 全匹配、{counts.get('residual', 0)} 有残余"
            domain_parts = [", ".join(f"{k}:{v}" for k, v in sorted(stats.get("types", {}).items()))]
            domain = stats.get("integer_min_max")
            if domain:
                domain_parts.append(f"int[{domain[0]}..{domain[1]}]")
            top_values = stats.get("top_values", [])[:3]
            if top_values:
                domain_parts.append("top=" + ", ".join(f"{x['value']}×{x['count']}" for x in top_values))
            kind_values = ", ".join(f"{kind}:{data['occurrences']}" for kind, data in stats.get("by_member_kind", {}).items())
            domain_text = "; ".join(domain_parts).replace("|", "\\|")
            lines.append(f"| `{child}` | {stats['occurrences']} | {status} | {hypothesis} — {evidence} | {domain_text} | {kind_values} |")
        lines.append("")
    lines += ["## 高置信新增映射", "", "| 码/码族 | 映射 | 新增 occurrence | 证据来源 |", "|---|---|---:|---|"]
    for code, info in result["new_field_mappings_by_code"].items():
        high = info.get("high")
        if high:
            lines.append(f"| `{code}` | {high.get('target', '')} | {high['newly_mapped_occurrences']:,} | {high.get('source', '')} |")
    lines += ["", "## 交叉验证", ""]
    validation = result["validation"]
    matrix = validation["cftp_signed_opponent_matrix"]
    lines += [
        f"- `cftp`: reciprocal pairings {matrix['reciprocal_pairing_consistent_rows']}/{matrix['rows']}; complete rounds with expected bye count {matrix['complete_rounds_with_expected_bye_count']}/{matrix['rows']}; partial rows {matrix['partial_or_unresolved_rows']}; widths `{matrix['width_histogram']}`. Zero means bye/empty slot.",
    ]
    date_check = validation["calendar_month_weekday"]
    for code in ("fxds", "dats"):
        item = date_check[code]
        counts = item["counts"]
        lines.append(f"- **`{code}.mont` 月基**：{counts.get('weekday_match_month_1_based', 0):,} 条完整年月日+weekday 记录全部按 1-based 月份命中；1-based 不匹配 {counts.get('weekday_mismatch_month_1_based', 0)}。星期编码 1=Sun…7=Sat。`stmn/enmn` 是另一套季节窗口字段，不由本结果推定。")
    exe_check = validation["exe_enum_crosscheck"]
    bit_domains = validation["enum_value_domains"]
    mtrl_counts = bit_domains.get("mtrl", {}).get("counts", {})
    drrl_counts = bit_domains.get("drrl", {}).get("counts", {})
    dtfl_counts = bit_domains.get("dtfl", {}).get("counts", {})
    lines.append(f"- **枚举值域命中**：`stvd.spld`→`spcd`、`stvd.tvty/tvmt`→`tvts/tvmt`、`fxds.strl`→`nstr`、`dats.hdty/sfty/fxor`→`spcd/spcd/fixture_order` 均为完整值域命中；`subr` 的 {exe_check['observed_occurrences']:,} 个观察值中 {exe_check['observed_values_in_master']:,} 命中 master、{exe_check['observed_values_in_exe_table']:,} 命中 EXE 表（两边 ID 集相等：{exe_check['master_equals_exe_id_set']}）。位域：`mtrl` 全分解 {mtrl_counts.get('fully_decomposed', 0)}、残余 {mtrl_counts.get('residual', 0)}；`drrl` 全分解 {drrl_counts.get('fully_decomposed', 0)}、残余 {drrl_counts.get('residual', 0)}；`dtfl` 全分解 {dtfl_counts.get('fully_decomposed', 0)}、残余 {dtfl_counts.get('residual', 0)}，故 `dtfl` 只部分命中。完整值域/异常样本见 JSON。")
    tree_check = validation["index_tree_consistency"]
    lines.append(f"- **口径交叉核对**：decoded tree 与索引字段 occurrence 一致={tree_check['field_occurrences_match']}；`ftye` 与 member mode 一致 {result['source']['ftye_mode_consistency']['counts'].get('match', 0)}/{result['source']['decoded_members']}。")
    lines += ["", "## 欧冠与英超人类可读时间线（两个完整预设）", "", render_timeline_md(result), ""]
    fa = result.get("timelines", {}).get("fa_cup_round_offsets")
    if fa:
        lines += ["### 足总杯轮次相对日期规则（第三项交叉核验）", "", "`drdt` 首轮有完整模板日；后续轮次的 `pvrn/dyof`、`dat2.dyof` 是相对锚点/日期偏移。以下忠实列出编码，不将未解析的锚点强行换算成绝对日期。", "", "| 轮次 | 队伍 / 场次 | 抽签规则 | 比赛日期偏移 |", "|---:|---:|---|---|"]
        for row in fa.get("rounds", []):
            draw = row.get("draw_calendar_date")
            if draw:
                draw_text = f"{draw['template_date']} ({draw.get('weekday') or '?'})"
            elif row.get("draw_reference_pvrn") is not None:
                draw_text = f"pvrn={row['draw_reference_pvrn']}"
            else:
                draw_text = "relative"
            if row.get("draw_day_offset") is not None:
                offset = int(row["draw_day_offset"])
                draw_text += f"; dyof={offset:+d}d"
            if row.get("draw_time"):
                draw_text += f" {row['draw_time']}"
            fixture = "—"
            if row.get("fixture_day_offset") is not None:
                offset = int(row["fixture_day_offset"])
                fixture = f"dyof={offset:+d}d"
                if row.get("fixture_time"):
                    fixture += f" {row['fixture_time']}"
            lines.append(f"| {row['round_number']} | {row.get('number_teams', '?')} / {row.get('number_matches', '?')} | {draw_text} | {fixture} |")
        lines += ["", f"编码偏移分布：`dat2.dyof`={fa.get('fixture_day_offset_distribution', {})}；抽签 `dyof`={fa.get('draw_day_offset_distribution', {})}。", ""]
    lines += ["## 边界与未解项", "",
              "- 月份有两种字段约定：季节窗口 `stmn/enmn` 为 0 基；具体日历记录 `mont` 为 1..12，9,671 个完整日期+weekday 样本均支持 1 基。这与 PRESET_CONVERSION.md §3.2 对 `mont` 的 0 基表述冲突；本轮按直接语料证据呈现，未改该文件。", 
              "- `reports/editor_schema/EXE_ENUMS.md` 存在并已查阅；其 `subs` 82 项静态表与 `enum_extras.json` 为 master.json/语义映射的独立证据源。", 
              "- `AfxD` 的结构性角色（年份条件下的 fixture-date 集合包装器）为高置信，但字面缩写扩展仍未证实；`MtTv` 的电视收入解释仍为中置信，`cash` 不应一概解释成奖金。", 
              "- `cftp` 的符号已证明表示比赛两侧不同，正负号具体对应主/客场哪一边尚未由带球队名的真实赛程验证；两个异常行仍列为 partial。",
              "- 本报告是静态语料映射，不代表官方编辑器导入/运行验收；未知 occurrence 保留，不猜测剩余高频码。",
              "", "## 重跑", "", "```powershell", "python -I scripts/modding_preset_fieldmap.py", "```", "",
              "机器可读完整账本：`reports/editor_presets/preset_field_map.json`。"]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=SEM_DIR)
    parser.add_argument("--index", type=Path, default=INDEX_PATH)
    parser.add_argument("--schema", type=Path, default=SCHEMA_PATH)
    parser.add_argument("--output", type=Path, default=OUT_JSON)
    parser.add_argument("--markdown", type=Path, default=OUT_MD)
    args = parser.parse_args()
    result = analyze(args)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    args.markdown.write_text(render_markdown(result) + "\n", encoding="utf-8")
    cov = result["coverage"]
    print(f"decoded={result['source']['decoded_members']} fields={result['source']['field_occurrences']}")
    print(f"weighted schema coverage: {cov['occurrence_weighted_before_percent']:.2f}% -> "
          f"{cov['occurrence_weighted_after_high_only_percent']:.2f}% (high only) -> "
          f"{cov['occurrence_weighted_after_high_and_medium_percent']:.2f}% (high+medium)")
    print(f"outputs: {args.output} ; {args.markdown}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
