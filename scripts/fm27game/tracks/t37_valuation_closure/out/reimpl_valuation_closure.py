"""Evidence-bounded primitives for FM27 valuation build 26797085.

This deliberately does not pretend to implement the unresolved 0x1605D50
valuation formula. Confirmed: 81-slot position dispatch and the separate
0x1407F20 transfer-value hysteresis/store primitive.
"""
BUILD = "Steam 26797085"
MAIN_RVA = 0x1605D50
HYSTERESIS_RVA = 0x1407F20
JUMP_TABLE_RVA = 0x4E87920
DEFAULT_TARGET = 0x162C81C

_targets = [DEFAULT_TARGET] * 81
for _i, _target in {
    0: 0x162F018, 10: 0x162C73A, 20: 0x162C73A,
    30: 0x162DD83, 40: 0x162DD83, 50: 0x162F06E,
    60: 0x162DE38, 70: 0x162DE38, 80: 0x162F0C5,
}.items():
    _targets[_i] = _target
POSITION_TARGETS = tuple(_targets)


def i32(value: int) -> int:
    value &= 0xFFFFFFFF
    return value if value < 0x80000000 else value - 0x100000000


def position_target(raw_value: int) -> int:
    """Model dispatch at 0x162C71C..0x162C738; raw_value is the encoded key."""
    index = (raw_value - 0x68BA) & 0xFFFFFFFF
    return POSITION_TARGETS[index] if index <= 0x50 else DEFAULT_TARGET


def update_transfer_value(calculated: int, current: int) -> tuple[int, bool]:
    """Return (value, wrote) for the transfer-value field pair.

    Models signed dword operations at 0x1407F89..0x1407FBB, including LEA
    wraparound. `wrote=False` is the conditional skip-store path.
    """
    calc, cur = i32(calculated), i32(current)
    edx = cur if cur < 250001 else calc
    upper = i32(calc + 25000)
    if cur < 250001 and edx <= upper:
        return cur, False
    if edx <= upper:
        calc = edx
    return i32(calc), True


def predict_transfer_value(*_args, **_kwargs):
    raise NotImplementedError(
        "The complete 0x1605D50 main formula is not closed; no heuristic is "
        "presented as original logic. See REPORT.md."
    )


if __name__ == "__main__":
    assert len(POSITION_TARGETS) == 81
    assert position_target(0x68BA) == 0x162F018
    assert position_target(0x68BA + 10) == 0x162C73A
    assert position_target(0x68BA + 80) == 0x162F0C5
    assert position_target(0x68BA + 81) == DEFAULT_TARGET
    assert update_transfer_value(100000, 110000) == (110000, False)
    assert update_transfer_value(100000, 130001) == (100000, True)
    assert update_transfer_value(100000, 250001) == (100000, True)
    assert update_transfer_value(-100000, 0) == (-100000, True)
    print("confirmed primitives: PASS; main formula: NOT CLOSED")
