#!/usr/bin/env python3
"""Shared accessors for bundled, metadata-only schema modules."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMAS_DIR = ROOT / "schemas"


def schema_path(name: str) -> Path:
    return SCHEMAS_DIR / name


def load_module(name: str):
    path = schema_path(name)
    if path.is_dir():
        try:
            from .rebuild_schemas import load_report
        except ImportError:  # Direct script execution puts scripts/ on sys.path.
            from rebuild_schemas import load_report
        return load_report(name)
    return json.loads(path.read_text(encoding="utf-8"))


def require_module(name: str):
    """Load metadata or explain how to prepare optional BYOG report inputs."""
    try:
        return load_module(name)
    except FileNotFoundError as exc:
        raise FileNotFoundError(
            f"Missing schema metadata {name!r}. Run scripts/rebuild_schemas.py "
            "for split reports, or follow schemas/README.md for optional BYOG inputs."
        ) from exc


def field_code(field: dict) -> str:
    """Read full or sanitized rule identifiers without inventing a code."""
    return field.get("code") or field["property_id"]


def new_field_codes(data: dict) -> set[str]:
    """Return explicit new codes plus uniquely identifiable sanitized rows.

    Sanitization removes the code from some FM27-new rows. A name/type join is
    accepted only when it identifies one declaration; ambiguous rows remain
    unclassified rather than receiving a guessed business meaning.
    """
    fields = data["fields"]
    codes = set()
    for row in data.get("fm27_new_fields", []):
        if row.get("code"):
            codes.add(row["code"])
            continue
        matches = [field_code(field) for field in fields
                   if field.get("name_en") == row.get("name_en")
                   and field.get("value_type") == row.get("value_type")]
        if len(matches) == 1:
            codes.add(matches[0])
    return codes
