"""Evidence-bounded reimplementation fragments for FM27 build 26797085.

This is deliberately NOT a fabricated full squad-building/administration model.
It exactly models the visible bitmask traversal at RVA 0x3E3EB70 only.
"""
from __future__ import annotations

# From movabs rbx, 0x30038000182000b7 at RVA 0x3E3EB7F.
# The helper checks i = enum_value - 6 with BT, for enum values 1..0x53.
ENUM_MASK = 0x30038000182000B7
ENUM_FIRST = 1
ENUM_STOP_EXCLUSIVE = 0x54


def enabled_enum_values(mask: int = ENUM_MASK) -> list[int]:
    """Return loop indices which pass `bt mask, (i - 6)` in RVA 0x3E3EB90..9E."""
    if not 0 <= mask <= 0xFFFFFFFFFFFFFFFF:
        raise ValueError("mask must be uint64")
    return [i for i in range(ENUM_FIRST, ENUM_STOP_EXCLUSIVE)
            if 0 <= i - 6 < 64 and ((mask >> (i - 6)) & 1)]


def aggregate_predicate(predicate_results: dict[int, int], mask: int = ENUM_MASK) -> int:
    """Mirror RVA 0x3E3EB70: return 1 on first predicate result 2; else 2.

    `predicate_results` supplies the result of the virtual/helper predicate invoked
    for each enabled enum. The downstream meaning of the enum cases and predicate
    (RVA 0x3E38FB0) is not inferred here. Missing entries are treated as non-2.
    """
    for enum_value in enabled_enum_values(mask):
        if predicate_results.get(enum_value) == 2:
            return 1
    return 2


if __name__ == "__main__":
    cases = enabled_enum_values()
    print({"mask": hex(ENUM_MASK), "enabled_values": cases,
           "none_match": aggregate_predicate({}),
           "first_match": aggregate_predicate({cases[0]: 2}) if cases else None})
