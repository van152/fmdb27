#!/usr/bin/env python3
"""Conservative FM27 PPM u64 helpers. Unknown behavior is deliberately not invented."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

MASK64 = (1 << 64) - 1
# Names are only those supported by the predecessor report; remaining IDs are unknown.
KNOWN_LABELS = {
    12: "Likes to Shoot with Power (reported; not verified as mutex)",
    13: "Likes to Shoot with Finesse (reported; not verified as mutex)",
    14: "Likes to Play Short Simple Passes (reported; not verified as mutex)",
    15: "Likes to Play Long Balls (reported; not verified as mutex)",
    63: "Plays Ball With Feet (goalkeeper variant; reported, not observed in this snapshot)",
}

@dataclass(frozen=True)
class MutexCheck:
    bits: tuple[int, int]
    name: str
    provenance: str

# Historical claims retained as hypotheses, not rules: live full-population check
# contradicted the claimed 12/13 exclusion. No matrix can be inferred from that.
REPORTED_MUTEX_HYPOTHESES = (
    MutexCheck((12, 13), "power_vs_finesse", "T27 report; contradicted by 11 simultaneous masks in T36 snapshot"),
    MutexCheck((14, 15), "short_vs_long", "T27 report; no violations observed in T36 snapshot"),
)

# Extracted directly from game_plugin.dll RVA 0x04F1BD50. These are raw
# (mask_a, mask_b) qword records used by 0x01659FA0 and 0x03E2C270;
# do not interpret as a complete/symmetric mutex matrix without the callers.
RULE_TABLE_MASK_PAIRS = (
    (0x0000000000000002,0x0000000000000001),(0x0000000000000004,0x0000000000000001),
    (0x0010000000000000,0x0000000000000002),(0x0000000000000004,0x0000000000000002),
    (0x0010000000000000,0x0000000000000004),(0x0010000000000000,0x0000000000000008),
    (0x0000000080000000,0x0000000000000008),(0x0000000200000000,0x0000000000000008),
    (0x0000010000000000,0x0000000000000010),(0x0040000000000000,0x0000000000000010),
    (0x0000000200000000,0x0000000000000020),(0x0000000200000000,0x0000000000000040),
    (0x0000000000000080,0x0000000000000040),(0x0000080000000000,0x0000000000000040),
    (0x0000800000000000,0x0000000000000080),(0x0000000002000000,0x0000000000000100),
    (0x0100000000000000,0x0000000000000100),(0x0000000001000000,0x0000000000000200),
    (0x0000000000000400,0x0000000000001000),(0x0010000000000000,0x0000000000002000),
    (0x0040000000000000,0x0000000000002000),(0x0000000000040000,0x0000000080000000),
    (0x0000000200000000,0x0000000100000000),(0x0010000000000000,0x1000000000000000),
    (0x0010000000000000,0x8000000000000000),(0x0010000000000000,0x0000200000000000),
    (0x0100000000000000,0x0000002000000000),(0x0000004000000000,0x0008000000000000),
    (0x0010000000000000,0x0000001000000000),(0x0100000000000000,0x0000008000000000),
    (0x0000000400000000,0x0000000000080000),(0x0000000000000020,0x0000000000080000),
    (0x0000000000002000,0x0000000001000000),(0x0000040000000000,0x0000000008000000),
    (0x0010000000000000,0x0000008000000000),(0x0200000000000000,0x0000008000000000),
    (0x0400000000000000,0x0000008000000000),(0x0000000000000002,0x0000008000000000),
    (0x0000000000000001,0x0400000000000000),(0x0000000000000002,0x0200000000000000),
)

def mask_pair_bit_indices() -> tuple[tuple[int | None, int | None], ...]:
    """Return one-hot bit indices for the extracted raw rule-table records."""
    def bit(mask: int) -> int | None:
        return mask.bit_length()-1 if mask and not(mask & (mask-1)) else None
    return tuple((bit(a), bit(b)) for a,b in RULE_TABLE_MASK_PAIRS)

def normalize_mask(value: int) -> int:
    """Return the low 64 bits; reject negative/non-integer input."""
    if not isinstance(value, int) or value < 0:
        raise ValueError("PPM mask must be a non-negative integer")
    return value & MASK64

def active_bits(value: int) -> tuple[int, ...]:
    mask = normalize_mask(value)
    return tuple(i for i in range(64) if mask & (1 << i))

def bit_label(bit: int) -> str:
    if not 0 <= bit < 64:
        raise ValueError("bit must be in [0, 63]")
    return KNOWN_LABELS.get(bit, f"unknown_ppm_bit_{bit}")

def reported_hypothesis_hits(value: int) -> tuple[str, ...]:
    """Return simultaneous bits in prior reported pairs; this does not imply invalid data."""
    mask = normalize_mask(value)
    return tuple(h.name for h in REPORTED_MUTEX_HYPOTHESES
                 if all(mask & (1 << b) for b in h.bits))

def summarize_masks(values: Iterable[int]) -> dict:
    counts = [0] * 64
    nonzero = 0
    players = 0
    pairs = {h.name: 0 for h in REPORTED_MUTEX_HYPOTHESES}
    for value in values:
        players += 1
        mask = normalize_mask(value)
        nonzero += mask != 0
        for bit in active_bits(mask):
            counts[bit] += 1
        for name in reported_hypothesis_hits(mask):
            pairs[name] += 1
    return {"players": players, "nonzero_masks": nonzero,
            "bit_counts": counts, "active_bits": [i for i, n in enumerate(counts) if n],
            "reported_pair_cooccurrences": pairs}

if __name__ == "__main__":
    import json, sys
    masks = (int(s, 0) for s in sys.argv[1:])
    print(json.dumps(summarize_masks(masks), indent=2))
