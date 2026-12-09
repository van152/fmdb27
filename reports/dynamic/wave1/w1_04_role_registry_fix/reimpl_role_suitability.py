"""Fail-closed FM27 role-registry decoder and suitability placeholder.

Only the 0x58 lookup-record layout is inferred from static code. No numeric
suitability formula is implemented because the live capture has no ratings or
attribute weights and no native suitability consumer has been verified.
"""
from __future__ import annotations
import struct

STRIDE = 0x58


def decode_records(raw: bytes) -> list[dict]:
    if len(raw) % STRIDE:
        raise ValueError("registry byte span is not divisible by 0x58")
    rows = []
    for i in range(len(raw) // STRIDE):
        rec = raw[i * STRIDE:(i + 1) * STRIDE]
        qwords = struct.unpack("<11Q", rec)
        rows.append({
            "index": i,
            "raw_hex": rec.hex(),
            "u64_slots": [f"0x{x:x}" for x in qwords],
            "u32_words": list(struct.unpack("<22I", rec)),
            "f32_words": [struct.unpack_from("<f", rec, o)[0] for o in range(0, STRIDE, 4)],
            "lookup_key_candidate": f"0x{qwords[0]:x}",
            "field_semantics": "unresolved beyond first-qword lookup comparison",
        })
    return rows


def role_suitability(*args, **kwargs):
    """Return None, never a fabricated score; formula is not evidenced yet."""
    return None


def formula_status() -> dict:
    return {
        "implemented": False,
        "score": None,
        "reason": "No verified native suitability consumer, role weight vector, normalization, or matching oracle is available in supplied captures.",
    }
