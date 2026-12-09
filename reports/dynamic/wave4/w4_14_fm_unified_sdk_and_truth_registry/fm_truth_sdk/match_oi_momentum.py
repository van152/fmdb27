"""Bounded match helpers. Momentum equation is documented in W3-A5; PCG update is the observed state transition."""
MASK64 = (1 << 64) - 1
PCG_MULTIPLIER = 0x5851F42D4C957F2D


def momentum(a, b):
    """Return 2A/(A+B)-1, or zero for an empty total."""
    total = a + b
    return 0.0 if total == 0 else 2.0 * a / total - 1.0


def pcg_step(state, increment):
    """Return next 64-bit state; does not claim to implement all FM RNG call sites."""
    return (int(state) * PCG_MULTIPLIER + int(increment)) & MASK64


def qme_attribute_bucket(raw):
    """Observed QME attribute conversion clamp(trunc((raw+2)/5),1,20)."""
    return max(1, min(20, int((int(raw) + 2) / 5)))

# OI constant tables are not included: the supplied audited evidence does not
# establish a canonical machine-readable table in this package.
