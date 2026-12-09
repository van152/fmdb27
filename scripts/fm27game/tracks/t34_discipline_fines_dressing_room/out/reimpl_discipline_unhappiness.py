#!/usr/bin/env python3
"""Evidence-bounded Python reimplementation of decoded FM27 discipline fragments.

This is not a full game-state simulator: the trigger/status logic at 0x155D9E00
is virtualized and remains unresolved. Functions here encode only observed integer
operations and visible gates. Inputs/return codes are raw values, not named game
semantics. Running this module executes deterministic unit-style assertions.
"""
from __future__ import annotations
from dataclasses import dataclass

PRNG_MULTIPLIER = 0x5851F42D4C957F2D
PRNG_SEED_MULTIPLIER = 0xA4E7735A4C957F2D
PRNG_SEED_ADDEND = 0x5851F42D4C957F2E
MASK64 = (1 << 64) - 1


def clamp(value: int, low: int, high: int) -> int:
    return min(high, max(low, int(value)))


def signed8(value: int) -> int:
    value &= 0xFF
    return value - 0x100 if value & 0x80 else value


def approx_scale_fifth_signed(value: int, low: int = 2, high: int = 20) -> int:
    """Implements imul 0x6667/add 0xCCCE/sar 17 + correction/clamp.

    The multiplier/shift is approximately 0.2*x (one fifth), not x/20; later
    bounds depend on the caller. This labels the arithmetic, not the field.
    """
    x = signed8(value)
    product = x * 0x6667 + 0xCCCE
    # arithmetic shift matches sar; correct truncation for negatives using the
    # same positive-bias construction as the machine sequence.
    q = (product >> 17) + (1 if product < 0 else 0)
    return clamp(q, low, high)


def fine_grade_table_branch(input_byte: int, table_value: int) -> int:
    """Decoded 0x2F02E30 branch: input < 10 -> 0xFF, else product >> 11.

    The caller supplies the already-indexed table byte; table selection and the
    other contract-backed branch are deliberately kept explicit.
    """
    a = input_byte & 0xFF
    if a < 10:
        return 0xFF
    return ((table_value & 0xFF) * a * 0xCD >> 11) & 0xFF


def grade_delta_score(current_grade: int, baseline_grade: int, current_score: int) -> int:
    """Observed 0x2F003D0 score adjustment: score += (grade-baseline)*20; clamp."""
    return clamp(current_score + (int(current_grade) - int(baseline_grade)) * 20, 0, 1000)


def response_category(case: int, response_nonzero: bool = False,
                      response_kind: int = 0) -> int:
    """Visible 0x2F03CC0 cases only; unsupported/default cases return 0."""
    if case == 0:
        return 1
    if case == 1:
        return 2
    if case == 3 and response_nonzero and response_kind == 2:
        return 4
    if case == 3 and response_nonzero:
        return 3
    return 0


def date_cycle_step(day_code: int, year: int, day_of_year: int,
                    leap_year: bool) -> int:
    """Small, bounded calendar fragment corresponding to observed record loop.

    This exposes the decoded constants but is NOT claimed to reproduce all
    record selection semantics. day_code is reduced modulo 512 as in the code.
    """
    cycle = 366 if leap_year else 365
    # The disassembly encodes year/day cycling around -302/-301. Keep the
    # observable limit checks and return a normalized low 9-bit day component.
    delta = -301 if leap_year else -302
    candidate = (int(day_code) + int(day_of_year) + delta + (int(year) * 0x47AF >> 16))
    return candidate & 0x1FF if cycle in (365, 366) else int(day_code) & 0x1FF


@dataclass
class TLSRandomState:
    """Pure model of the state update only; not the game's output transform."""
    state: int
    increment: int = 1

    @classmethod
    def seeded(cls, seed: int) -> "TLSRandomState":
        seed32 = int(seed) & 0xFFFFFFFF
        state = (seed32 * PRNG_SEED_MULTIPLIER + PRNG_SEED_ADDEND) & MASK64
        return cls(state=state, increment=1)

    def advance(self) -> int:
        self.state = (self.state * PRNG_MULTIPLIER + self.increment) & MASK64
        return self.state


def unhappy_rule_entry(rule_type: int, completed_marker: int) -> None:
    """Visible precondition of decoded rule entry; does not simulate hidden rule."""
    if rule_type != 3:
        raise ValueError("observed rule gate requires rule byte +0x1A == 3")
    if (completed_marker & 0xFFFFFFFF) != 0x6D706C75:
        raise ValueError("expected observed 0x6D706C75 completed marker")
    raise NotImplementedError(
        "full unhappiness/escalation transition is not recoverable from the "
        "virtualized 0x155D9E00 implementation"
    )


def transfer_request_match(record_year: int, expected_year: int,
                           record_day_flags: int, required_flag: int = 1,
                           state_byte: int = 0) -> bool:
    """Raw visible record predicate fragment; does not identify request severity."""
    return (int(record_year) == int(expected_year)
            and (int(record_day_flags) & 0x1FF) == required_flag
            and (int(state_byte) & 0xFF) >= 0xFE)


def self_test() -> None:
    assert clamp(-1, 0, 1000) == 0
    assert clamp(1001, 0, 1000) == 1000
    assert grade_delta_score(5, 3, 400) == 440
    assert grade_delta_score(1, 9, 20) == 0
    assert fine_grade_table_branch(9, 255) == 0xFF
    assert fine_grade_table_branch(10, 255) == (255 * 10 * 0xCD >> 11) & 0xFF
    assert response_category(0) == 1
    assert response_category(1) == 2
    assert response_category(3, True, 2) == 4
    assert response_category(99) == 0
    assert approx_scale_fifth_signed(40) == 8
    assert approx_scale_fifth_signed(20) == 4
    assert TLSRandomState.seeded(1).advance() != 0
    assert transfer_request_match(2027, 2027, 1, state_byte=0xFE)


if __name__ == "__main__":
    self_test()
    print("PASS: decoded discipline fragments; full hidden state machine is intentionally not simulated")
