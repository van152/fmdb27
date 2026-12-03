"""Bitfield helpers for the observed FM27 ball-physics BTA tables.

Words are little-endian on disk.  For populated tables the maximal strictly
increasing low-bit field is table-specific; this module reports that field and
the remaining high bits without assigning physical units that the asset does
not label.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass


# Maximal low-bit widths validated against the shipped BTA corpus.  Tables 1
# and 3 have no words, so no split can be inferred for them.
LOW_FIELD_BITS = {0: 26, 2: 20, 4: 10, 5: 14, 6: 20}


@dataclass(frozen=True)
class PackedWord:
    raw_u32: int
    low_value: int
    high_value: int
    low_bits: int

    @property
    def high_bits(self) -> int:
        return 32 - self.low_bits

    @property
    def low_unit_fraction(self) -> float:
        """Numerical normalization only; this is not an established unit."""
        return self.low_value / (1 << self.low_bits)

    @property
    def high_unit_fraction(self) -> float:
        """Numerical normalization only; this is not an established unit."""
        return self.high_value / (1 << self.high_bits)


def decode_word(word: int, low_bits: int) -> PackedWord:
    """Split a u32 into its low ``low_bits`` and remaining high bits."""
    if type(word) is not int or not 0 <= word <= 0xFFFFFFFF:
        raise ValueError("word must be an unsigned 32-bit integer")
    if type(low_bits) is not int or not 1 <= low_bits <= 31:
        raise ValueError("low_bits must be in 1..31")
    low_mask = (1 << low_bits) - 1
    return PackedWord(word, word & low_mask, word >> low_bits, low_bits)


def monotonicity(rows, low_bits: int) -> dict:
    """Count adjacent row pairs that descend/equal after low-bit extraction."""
    low_mask = (1 << low_bits) - 1
    descending = equal = pairs = 0
    for row in rows:
        previous = None
        for word in row:
            value = word & low_mask
            if previous is not None:
                pairs += 1
                if value < previous:
                    descending += 1
                elif value == previous:
                    equal += 1
            previous = value
    return {"adjacent_pairs": pairs, "descending": descending, "equal": equal,
            "strictly_increasing": pairs > 0 and descending == 0 and equal == 0}


def split_width_evidence(rows, low_bits: int) -> dict:
    """Verify the maximal split: k bits are strict, while k+1 fails."""
    accepted = monotonicity(rows, low_bits)
    wider = monotonicity(rows, low_bits + 1)
    if not accepted["strictly_increasing"]:
        raise ValueError(f"low {low_bits}-bit field is not strictly increasing")
    if wider["strictly_increasing"]:
        raise ValueError(f"low {low_bits + 1}-bit field is also strictly increasing")
    return {"low_bits": low_bits, "high_bits": 32 - low_bits,
            "maximal_strict_low_field": True, "at_width": accepted,
            "at_width_plus_one": wider}


def table_word_stats(rows, low_bits: int) -> dict:
    """Return auditable integer ranges/distributions for both packed fields."""
    low_mask = (1 << low_bits) - 1
    low_min = high_min = None
    low_max = high_max = None
    low_unique = set()
    high_counts = Counter()
    word_count = 0
    for row in rows:
        for word in row:
            low = word & low_mask
            high = word >> low_bits
            word_count += 1
            low_min = low if low_min is None else min(low_min, low)
            low_max = low if low_max is None else max(low_max, low)
            high_min = high if high_min is None else min(high_min, high)
            high_max = high if high_max is None else max(high_max, high)
            low_unique.add(low)
            high_counts[high] += 1
    if not word_count:
        return {"word_count": 0, "low_bits": low_bits, "high_bits": 32-low_bits,
                "low_range": None, "high_range": None, "low_unique": 0,
                "high_unique": 0, "high_value_counts": {}}
    return {"word_count": word_count, "low_bits": low_bits,
            "high_bits": 32-low_bits, "low_range": [low_min, low_max],
            "high_range": [high_min, high_max], "low_unique": len(low_unique),
            "high_unique": len(high_counts),
            "high_value_counts": {str(k): v for k, v in sorted(high_counts.items())}}
