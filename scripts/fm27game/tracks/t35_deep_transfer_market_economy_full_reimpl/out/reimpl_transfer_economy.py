"""Evidence-bounded FM27 transfer-economy reference implementation.

Only behavior directly supported by repository evidence is implemented as exact.
Unknown game decisions intentionally raise NotImplementedError rather than inventing formulas.
"""
from __future__ import annotations
from dataclasses import dataclass
import struct

MAX_WEEKLY_WAGE = 30_000_000
RENEWAL_MULTIPLIER = 1.1  # float32 constant 0x3F8CCCCD at RVA 0x4C5D400
AMOUNT_NONE = 0xFFFFFFFF
CONDITION_NONE = 0xFFFF
CLAUSE_VECTOR_OFFSET = 0x68

@dataclass(frozen=True)
class Clause:
    amount: int
    condition: int
    kind: int

    @classmethod
    def from_record(cls, raw: bytes) -> "Clause":
        """Decode live in-memory 8-byte entry: little-endian u32/u16/u16.

        The `rol ax,8` at serialization dispatch sites reverses byte order when
        constructing serialized condition payloads; it does not describe the
        host-endian layout of contract+0x68 live vector records.
        """
        if len(raw) != 8:
            raise ValueError("clause record must be exactly 8 bytes")
        return cls(int.from_bytes(raw[0:4], "little"),
                   int.from_bytes(raw[4:6], "little"),
                   int.from_bytes(raw[6:8], "little"))

    def encode(self) -> bytes:
        if not (0 <= self.amount <= 0xFFFFFFFF and 0 <= self.condition <= 0xFFFF and 0 <= self.kind <= 0xFFFF):
            raise ValueError("field outside serialized width")
        return (self.amount.to_bytes(4, "little") + self.condition.to_bytes(2, "little")
                + self.kind.to_bytes(2, "little"))

    @property
    def has_amount(self) -> bool:
        return self.amount != AMOUNT_NONE

    @property
    def has_condition(self) -> bool:
        return self.condition != CONDITION_NONE


def weekly_wage_cap(requested: int) -> int:
    """Clamp requested wage using FULL_CONTRACT field cap (RVA 0x24136A0)."""
    if not isinstance(requested, int):
        raise TypeError("requested wage must be integer")
    return min(max(requested, 0), MAX_WEEKLY_WAGE)


def _f32(value: float) -> float:
    return struct.unpack("<f", struct.pack("<f", value))[0]


def renewal_wage(old_wage: int) -> int:
    """Emulate `cvtsi2ss; mulss 1.1f; cvttss2si` at RVA 0x2413CC2-0x2413CD9."""
    if not isinstance(old_wage, int) or old_wage < 0:
        raise ValueError("old wage must be a non-negative integer")
    converted = _f32(float(old_wage))
    product = _f32(converted * _f32(RENEWAL_MULTIPLIER))
    return int(product)  # cvttss2si truncates toward zero


def capped_component(base: int, factor: int) -> int:
    """Model the observed positive component cap in 0x24136A0.

    Native sequence: signed `imul base,factor`, compare with 0x1DCD6500,
    select 30,000,000 when product >= that threshold. The caller has eligibility
    and factor-source logic not represented by this helper.
    """
    value = base * factor
    if value < 0:
        raise ValueError("the observed cap path is reached only after nonnegative factor validation")
    return min(value, MAX_WEEKLY_WAGE)


def parse_clause_records(data: bytes) -> list[Clause]:
    if len(data) % 8:
        raise ValueError("clause vector byte length must be a multiple of 8")
    return [Clause.from_record(data[i:i+8]) for i in range(0, len(data), 8)]


def agent_personality(raw_eight_bytes: bytes) -> tuple[int, ...]:
    """Expose the observed AGENT+0x48 personality bytes; semantics unconfirmed."""
    if len(raw_eight_bytes) != 8:
        raise ValueError("agent personality is 8 bytes")
    return tuple(raw_eight_bytes)


def judge_transfer_offer(*_args, **_kwargs):
    """Not implemented: 0xDBB790's final thresholds and accept/reject assignments are unknown."""
    raise NotImplementedError("0xDBB790 is only partially decoded; no 1:1 offer judgement is supported")


def clause_settlement(*_args, **_kwargs):
    """Not implemented: clause-kind business semantics/settlement are not mapped."""
    raise NotImplementedError("kind-to-settlement mapping is not established by current evidence")
