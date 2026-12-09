"""Evidence-bounded reconstruction primitives for FM27 build 26797085.

This module is executable, but intentionally does NOT claim to reproduce the
entire 0x1605D50 valuation function. Only the observed position dispatch and
0x1407F20 field-pair update logic are implemented. Main formula and the
0x1639A60/0x163AE40 call semantics remain unresolved; `predict_transfer_value`
therefore raises instead of inventing a valuation formula.
"""
from __future__ import annotations

BUILD = "Steam 26797085"
MAIN_RVA = 0x1605D50
CLAMP_RVA = 0x1407F20
JUMP_TABLE_RVA = 0x4E87920
THRESHOLD = 250001
WINDOW = 25000
DEFAULT_TARGET = 0x162C81C

# Exact 81 table slots, decoded from signed RVA-relative dwords at 0x4E87920.
# Values are destination RVAs. The repeated entries are retained per slot.
_POSITION_TARGETS = [DEFAULT_TARGET] * 81
for _slot, _target in {
    0: 0x162F018,
    10: 0x162C73A, 20: 0x162C73A,
    30: 0x162DD83, 40: 0x162DD83,
    50: 0x162F06E,
    60: 0x162DE38, 70: 0x162DE38,
    80: 0x162F0C5,
}.items():
    _POSITION_TARGETS[_slot] = _target
POSITION_TARGETS = tuple(_POSITION_TARGETS)

def signed_i32(value: int) -> int:
    """Interpret low 32 bits as signed, matching x86 dword operations."""
    value &= 0xFFFFFFFF
    return value if value < 0x80000000 else value - 0x100000000

def position_target(raw_value: int) -> int:
    """Model 0x162C71C..0x162C738 table selection; input is pre-offset value."""
    index = (raw_value - 0x68BA) & 0xFFFFFFFF
    if index > 0x50:
        return DEFAULT_TARGET
    return POSITION_TARGETS[index]

def transfer_value_hysteresis(calculated: int, current: int) -> tuple[int, bool]:
    """Exact transfer-value pair rule from 0x1407F89..0x1407FBB.

    Returns (result, wrote). Integer addition and signed comparisons model the
    32-bit x86 instructions. `wrote=False` means the assembly skips the store.
    """
    calc = signed_i32(calculated)
    cur = signed_i32(current)
    edx = cur
    keep_eligible = edx < THRESHOLD
    if edx >= THRESHOLD:
        edx = calc  # cmovge edx,eax
    upper = signed_i32(calc + WINDOW)  # lea r8d,[rax+0x61a8]
    if keep_eligible and edx <= upper:
        return cur, False
    if edx <= upper:
        calc = edx  # cmovle eax,edx
    return signed_i32(calc), True

def predict_transfer_value(*_args, **_kwargs):
    """Not implemented: the main formula is not yet established from evidence."""
    raise NotImplementedError(
        "0x1605D50 is only partially decomposed; see REPORT.md and segments JSON. "
        "No calibrated or guessed formula is presented as an original-logic reimplementation."
    )

if __name__ == "__main__":
    # Lightweight sanity cases for the confirmed branches only.
    assert position_target(0x68BA) == 0x162F018
    assert position_target(0x68BA + 10) == 0x162C73A
    assert position_target(0x68BA + 80) == 0x162F0C5
    assert position_target(0x68BA + 81) == DEFAULT_TARGET
    assert transfer_value_hysteresis(100000, 110000) == (110000, False)
    assert transfer_value_hysteresis(100000, 130001) == (100000, True)
    assert transfer_value_hysteresis(100000, 250001) == (100000, True)
    print("confirmed primitives: PASS; full valuation formula: NOT IMPLEMENTED")
