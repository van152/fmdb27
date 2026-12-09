#!/usr/bin/env python3
"""T36 evidence-based weak-foot / CA analysis helpers for FM27 build 26797085.

The CA calculation delegates to the independently transcribed T25 native solver;
this module does not invent undocumented position-retraining or body-growth rules.
"""
from __future__ import annotations
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
T25_OUT = ROOT / "tracks/t25_ca_rca_engine/out"
_ENGINE_PATH = T25_OUT / "fm27_ca_engine.py"
_spec = importlib.util.spec_from_file_location("fm27_ca_engine", _ENGINE_PATH)
if _spec is None or _spec.loader is None:
    raise ImportError(f"Cannot load T25 CA engine: {_ENGINE_PATH}")
_ca = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_ca)


def load_native_weights(path: Path | None = None) -> None:
    """Load the live-extracted T25 15x54 signed weight table."""
    doc = json.loads((path or T25_OUT / "weights_extracted.json").read_text(encoding="utf-8"))
    table = {}
    for name, row in doc.get("weight_table", {}).items():
        if not row or row.get("index") is None:
            continue
        values = row.get("weights_int8")
        if values is None:
            continue
        table[int(row["index"])] = [int(x) for x in values]
    if not table:
        raise ValueError("No 15x54 weights found in weights_extracted.json")
    _ca.set_weights(table)


def native_ca(pos15: list[int], attrs54: list[int], ca: int, mode: int = 0xFF) -> int:
    """Call the exact T25 CA/RCA solver (RVA 0x017590D0 model)."""
    if len(pos15) != 15 or len(attrs54) != 54:
        raise ValueError("Expected 15 position ratings and 54 attributes")
    return int(_ca.ca_for_position(pos15, attrs54, ca, mode))


def native_foot_weights(position_index: int, position_rating: int) -> dict:
    """Decode 0x017581E0's foot-slot weight selection for one position.

    The native code reads signed record bytes at record+0x2F/+0x30 (attribute
    indexes 24/25); if their positive maximum is absent, it uses the fallback
    float at RVA 0x04E98ED8[position]. The position factor is (rating-10)/10.
    """
    if not 0 <= position_index < 15:
        raise ValueError("position_index must be in [0,14]")
    rec = _ca._w(position_index)
    left = int(rec[24])
    right = int(rec[25])
    selected = max(left, right)
    fallback = float(_ca.FALLBACK[position_index])
    effective = float(selected) if selected > 0 else fallback
    factor = max(0.0, (int(position_rating) - 10) / 10.0)
    return {"weight_record_left_signed": left, "weight_record_right_signed": right,
            "selected_weight": effective, "source": "record" if selected > 0 else "fallback@0x04E98ED8",
            "position_factor": factor, "effective_contribution_weight": effective * factor}


def foot_raw_to_20(raw_rating: int) -> int:
    """0x01660F9F / 0x01661012 raw-foot display conversion; clamp 1..20."""
    x = int(raw_rating)
    # imul 0x6667; add 0xCCCE; arithmetic divide by 2^17 (positive x)
    mapped = (x * 0x6667 + 0xCCCE) >> 17
    return min(20, max(1, mapped))


def foot_sensitivity(pos15: list[int], attrs54: list[int], ca: int,
                     mode: int = 0xFF) -> dict:
    """Finite-difference CA response to the two foot ratings (attribute slots 24/25).

    This reports the native solver's discrete response, not a linear CA-per-point
    constant. The solver is nonlinear and may round to the same CA for adjacent
    foot values; the result depends on position, other attributes, and CA.
    """
    if len(attrs54) != 54:
        raise ValueError("Expected 54 attributes")
    base = list(map(int, attrs54))
    result = {"base_ca": native_ca(pos15, base, ca, mode), "left_foot": [], "right_foot": []}
    for idx, key in ((24, "left_foot"), (25, "right_foot")):
        points = []
        for v in range(1, 101):
            changed = base.copy()
            changed[idx] = v
            points.append({"raw_rating": v, "rating_1_to_20": foot_raw_to_20(v), "ca": native_ca(pos15, changed, ca, mode)})
        result[key] = points
    return result


def evaluate_player(record: dict) -> dict:
    """Analyze a T25 live-extracted player record; does not modify source data."""
    result = foot_sensitivity(record["positions"], record["attrs"], record["ca"])
    result.update({"uid": record.get("uid"), "name": record.get("name"),
                   "age": record.get("age"), "data_source": "T25 prior live read-only snapshot"})
    return result


if __name__ == "__main__":
    load_native_weights()
    print("T36 CA sensitivity adapter ready; native position retraining and body-growth equations are not yet recovered.")
