"""Evidence-bounded reference model for FM27 set-piece routine metadata.

Implements only routine-type lookup, instruction-kind whitelist validation, and
byte-record layout supported by the captured disassembly. It deliberately does
not invent positioning, marking, target selection, or free-kick shot/cross AI.
"""
from __future__ import annotations
import json
from pathlib import Path

CATALOG = Path(__file__).with_name("setpiece_routine_ai_catalog.json")

def load_catalog(path: Path = CATALOG) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))

def routine_type_map(catalog: dict) -> dict[int, str]:
    return {int(v["routine_type_id"]): k for k, v in catalog["routines"].items()
            if v.get("routine_type_id") is not None}

def allowed_instruction_values(catalog: dict, kind: int) -> tuple[int, ...]:
    table = catalog["instruction_adder"]["per_kind_whitelist"]
    try:
        return tuple(table[str(kind)]["allowed_values"])
    except KeyError as exc:
        raise ValueError(f"unknown instruction kind: {kind}") from exc

def validate_instruction(catalog: dict, kind: int, value: int) -> None:
    if value not in allowed_instruction_values(catalog, kind):
        raise ValueError(f"value {value} is not permitted for kind {kind}")

def encode_compact_record(kind: int, index: int, count: int) -> bytes:
    """Encode observed (kind,index,count) record; byte fields are range checked."""
    if any(not isinstance(x, int) or not 0 <= x <= 255 for x in (kind, index, count)):
        raise ValueError("record fields must be unsigned bytes")
    return bytes((kind, index, count))

def decode_compact_records(data: bytes) -> list[tuple[int, int, int]]:
    if len(data) % 3:
        raise ValueError("record buffer length is not a multiple of 3")
    return [tuple(data[i:i+3]) for i in range(0, len(data), 3)]

def serialize_type_blob(catalog: dict, routine_name: str, type_id: int) -> bytes:
    """Return exact literal bytes in a recorded vfunc[22] branch, if known."""
    routine = catalog["routines"][routine_name]
    blob = routine.get("serializer_vfunc22", {}).get("type_id_blobs", {}).get(str(type_id))
    if not blob or "bytes" not in blob:
        raise ValueError(f"no evidenced serializer bytes for {routine_name} type {type_id}")
    return bytes(blob["bytes"])

# No target/formation/scoring/shot-cross logic is implemented: evidence is absent.
if __name__ == "__main__":
    c = load_catalog()
    print(json.dumps({"routine_types": routine_type_map(c),
                      "instruction_kinds": len(c["instruction_adder"]["per_kind_whitelist"]),
                      "scope": "structural metadata only"}, indent=2))
