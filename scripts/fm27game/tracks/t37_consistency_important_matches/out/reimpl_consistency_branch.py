#!/usr/bin/env python3
"""Evidence-bounded emulation of one isolated native Consistency branch.

This is NOT a match-form/attribute scaling model. It reproduces only the
integer transform visible at game_plugin.dll RVA 0x2550E27..0x2550E50 when the
native object's sign-flag branch is taken. The object predicate and consumer
semantics remain unknown.
"""


def isolated_consistency_adjustment(raw: int, *, negative_object_flag: bool) -> int:
    """Return the local esi delta from the isolated branch, not an attribute multiplier.

    Native branch: if sign flag is set, raw > 97 yields +75; otherwise map
    floor((raw+2)*103/512), clamp to at least 1; add +50 if mapped value <16.
    When sign flag is clear, only raw == 20 yields +75. This describes a local
    score delta in a function of unknown purpose, not match performance.
    """
    if not isinstance(raw, int) or not 0 <= raw <= 100:
        raise ValueError("raw must be in the reported player-field range [0, 100]")
    if negative_object_flag:
        if raw > 97:
            return 75
        # The disassembly's low-word sign correction is zero in this range.
        mapped = max(1, ((raw + 2) * 103) >> 9)
        return 50 if mapped < 16 else 0
    return 75 if raw == 20 else 0
