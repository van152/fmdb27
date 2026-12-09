#!/usr/bin/env python3
"""Evidence-bounded FM27 star/scouting logic companion.

Only the observed signed divide-by-two widget primitive is implemented.
Unknown scoring/error functions fail closed; this is not an inferred formula.
"""
from __future__ import annotations

class FormulaNotResolved(RuntimeError):
    pass


def x86_signed_div2(value: int) -> int:
    """Arithmetic shift right by one as used by widget code near RVA 0x98B9F6."""
    value &= 0xFFFFFFFF
    signed = value if value < 0x80000000 else value - 0x100000000
    return signed // 2


def current_ability_stars(*args, **kwargs):
    raise FormulaNotResolved("CA-to-star mapping and relative reputation scales are unresolved")


def potential_ability_stars(*args, **kwargs):
    raise FormulaNotResolved("PA-to-star mapping, youth rules, and uncertainty are unresolved")


def scout_estimate(*args, **kwargs):
    raise FormulaNotResolved("Knowledge/JPA/JPP estimate error distribution is unresolved")
