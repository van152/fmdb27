"""Offline token classifier for FM localization strings."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import w6_02_ltc_codec as ltc

ENTITY_RE = ltc.TOKEN_ENTITY_RE
BRACE_RE = ltc.TOKEN_BRACE_RE
ANGLE_RE = ltc.TOKEN_ANGLE_RE
OBSERVED_ENGINE_LEXEMES = frozenset({
    "", "a", "an", "An", "m", "s", "upper", "Upper", "UPPER",
    "lower", "Lower", "lowercase",
})


class TokenError(ValueError):
    """Invalid token input or structure."""


def parse_entity_token(text: str) -> dict[str, str]:
    match = ENTITY_RE.fullmatch(text)
    if match is None:
        raise TokenError("entity token does not match the observed syntax")
    entity, remainder = match.groups()
    slot, _, modifier = remainder.partition("-")
    return {"entity": entity, "slot": slot, "modifier": modifier,
            "syntax": "entity", "semantic_status": "unassigned"}


def classify_brace(command: str, table_keys: set[str] | frozenset[str]) -> str:
    if command in OBSERVED_ENGINE_LEXEMES:
        return "observed_engine_lexeme"
    if command in table_keys:
        return "declension_table_key"
    return "unknown"


def table_keys(obj: dict) -> set[str]:
    return {key for block in obj.get("table_blocks", [])
            for table in block for key, _replacement in table.get("pairs", [])}


def analyze_texts(texts, known_table_keys: set[str] | frozenset[str] = frozenset()) -> dict:
    entities: dict[str, int] = {}
    modifiers: dict[str, int] = {}
    braces: dict[str, int] = {}
    angles: dict[str, int] = {}
    brace_classes: dict[str, int] = {}
    numeric_slots: dict[str, int] = {}
    named_slots: dict[str, int] = {}
    strings_scanned = 0
    strings_with_tokens = 0

    for text in texts:
        strings_scanned += 1
        has_token = False
        for entity, remainder in ENTITY_RE.findall(text):
            slot, _, modifier = remainder.partition("-")
            entities[entity] = entities.get(entity, 0) + 1
            modifiers[modifier] = modifiers.get(modifier, 0) + 1
            bucket = numeric_slots if slot.isdigit() else named_slots
            bucket[slot] = bucket.get(slot, 0) + 1
            has_token = True
        for command in BRACE_RE.findall(text):
            kind = classify_brace(command, known_table_keys)
            braces[command] = braces.get(command, 0) + 1
            brace_classes[kind] = brace_classes.get(kind, 0) + 1
            has_token = True
        for tag in ANGLE_RE.findall(text):
            angles[tag] = angles.get(tag, 0) + 1
            has_token = True
        strings_with_tokens += int(has_token)

    return {
        "strings_scanned": strings_scanned,
        "strings_with_tokens": strings_with_tokens,
        "entity_tokens": sum(entities.values()),
        "brace_tokens": sum(braces.values()),
        "angle_tokens": sum(angles.values()),
        "entities": dict(sorted(entities.items(), key=lambda item: (-item[1], item[0]))),
        "modifiers": dict(sorted(modifiers.items(), key=lambda item: (-item[1], item[0]))),
        "numeric_slots": dict(sorted(numeric_slots.items(), key=lambda item: (-item[1], item[0]))),
        "named_slots": dict(sorted(named_slots.items(), key=lambda item: (-item[1], item[0]))),
        "brace_commands": dict(sorted(braces.items(), key=lambda item: (-item[1], item[0]))),
        "brace_classification": dict(sorted(brace_classes.items())),
        "angle_tags": dict(sorted(angles.items(), key=lambda item: (-item[1], item[0]))),
        "classification_scope": "structural token forms only; no conditional syntax is inferred",
    }


def analyze_ltc_file(path: Path) -> dict:
    raw = path.read_bytes()
    obj = ltc.decode_ltc(raw)
    keys = table_keys(obj)
    return analyze_texts(ltc.iter_ltc_texts(raw), keys) | {
        "source_kind": "uncompressed_ltc",
        "language": obj["name"],
        "entries": obj["count"],
        "declension_table_keys": len(keys),
    }


def analyze_ltf_file(path: Path) -> dict:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        parsed = ltc.parse_ltf_lines(handle)
    texts = []
    for entry in parsed["entries"].values():
        if entry["neutral"] is not None:
            texts.append(entry["neutral"])
        texts.extend(entry["variants"].values())
    return analyze_texts(texts) | {
        "source_kind": "ltf",
        "keys": len(parsed["entries"]),
        "declension_table_keys": 0,
    }


def run_offline_checks() -> dict:
    keys = {"词形键"}
    result = analyze_texts([
        "[%team#1-short]{s} {词形键} <b>bold</b>",
        "plain",
        "[%person#author-surname]",
    ], keys)
    expected = {
        "strings_scanned": 3,
        "strings_with_tokens": 2,
        "entity_tokens": 2,
        "brace_tokens": 2,
        "angle_tokens": 2,
    }
    for key, value in expected.items():
        if result[key] != value:
            raise TokenError(f"synthetic token count mismatch for {key}: "
                             f"{result[key]} != {value}")
    if result["brace_classification"].get("declension_table_key") != 1:
        raise TokenError("synthetic declension table key was not classified")
    if result["brace_classification"].get("observed_engine_lexeme") != 1:
        raise TokenError("synthetic engine lexeme was not classified")
    if parse_entity_token("[%team#1-short]") != {
            "entity": "team", "slot": "1", "modifier": "short",
            "syntax": "entity", "semantic_status": "unassigned"}:
        raise TokenError("synthetic entity token decomposition failed")
    return {"strings_scanned": result["strings_scanned"],
            "entity_tokens": result["entity_tokens"],
            "brace_tokens": result["brace_tokens"],
            "angle_tokens": result["angle_tokens"],
            "validation_scope": "synthetic offline fixture"}


def selftest(verbose: bool = True) -> int:
    result = run_offline_checks()
    if verbose:
        print("Token DSL selftest: PASS; " +
              ", ".join(f"{key}={value}" for key, value in result.items()))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selftest", action="store_true")
    parser.add_argument("--ltc", type=Path, help="analyze an uncompressed .ltc file")
    parser.add_argument("--ltf", type=Path, help="analyze an .ltf template file")
    parser.add_argument("--json", action="store_true", help="emit JSON instead of a summary")
    args = parser.parse_args()
    if args.selftest:
        return selftest()
    try:
        if args.ltc is not None:
            result = analyze_ltc_file(args.ltc)
        elif args.ltf is not None:
            result = analyze_ltf_file(args.ltf)
        else:
            parser.error("--selftest, --ltc, or --ltf is required")
    except (OSError, ValueError, TokenError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        summary = {key: result[key] for key in ("strings_scanned", "strings_with_tokens",
                                                "entity_tokens", "brace_tokens", "angle_tokens")}
        print("Token analysis: PASS; " +
              ", ".join(f"{key}={value}" for key, value in summary.items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
