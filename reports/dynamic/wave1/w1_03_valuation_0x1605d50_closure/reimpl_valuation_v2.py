"""Evidence-bounded FM27 valuation reconstruction; no invented estimator.

Confirmed primitives only. The available capture has observed valuation but does
not provide a closed static def-use path or verified contract byte schema; hence
predict_valuation intentionally fails closed.
"""
from __future__ import annotations

BUILD = "26797085"
MAIN_RVA = 0x1605D50


def i32(x: int) -> int:
    x &= 0xffffffff
    return x if x < 0x80000000 else x - 0x100000000


def transfer_hysteresis(calculated: int, current: int) -> tuple[int, bool]:
    """0x1407F89..0x1407FBB primitive: return resulting value and store flag."""
    calc, cur = i32(calculated), i32(current)
    edx = calc if cur >= 250001 else cur
    upper = i32(calc + 25000)
    if cur < 250001 and edx <= upper:
        return cur, False
    return (edx if edx <= upper else calc), True


def predict_valuation(*_args, **_kwargs):
    raise NotImplementedError(
        "0x1605D50 end-to-end formula is not established. See REPORT.md; "
        "observed valuation must not be presented as a prediction."
    )
