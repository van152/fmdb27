"""FM27 build 26797085. Pure byte projections for verified parts of the tactics bridge."""
import struct
from bisect import bisect_left

TEAM_OFFSET = 0x2850
TEAM_BYTES = 0x26


def change_header(wire):
    """Read the seven common wire bytes in engine read order, preserving raw values."""
    kind, word, side, last = struct.unpack_from('<BIBB', wire)
    return {0x0D: kind, 0x08: word, 0x0E: side, 0x0C: last}


def project_team_change(event):
    """Object-kind 13. Map bytes written to the team object, including pointer value only."""
    if len(event) < 0x36 or event[0x0D] != 13:
        raise ValueError('expected a complete TEAM_TACTIC_CREATOR_CHANGE payload')
    return {TEAM_OFFSET + i: event[0x10 + i] for i in range(TEAM_BYTES)}


def instruction_difference(old, new):
    """Shared flags cleared by the loop at RVA 0x2707EE0 on two local masks."""
    if not (0 <= old < 1 << 128 and 0 <= new < 1 << 128):
        raise ValueError('expected two unsigned 128-bit masks')
    shared = old & new & ((1 << 84) - 2)
    return old & ~shared, new & ~shared


def named_five_band(value):
    """Five-way named export on valid levels 1..20. No claim about movement units."""
    if not 1 <= value <= 20:
        raise ValueError('level outside verified 1..20 domain')
    return (value - 1) // 4


def changed_positions(current, requested):
    """RVA 0x2AF19BD. Return the position pairs put into IP_TO_OOP_MAPPING_CHANGE."""
    if len(current) != 11 or len(requested) != 11:
        raise ValueError('expected eleven slot bytes per side')
    out = []
    for slot, (a, b) in enumerate(zip(bytes(current), bytes(requested))):
        before = slot if a == 255 else a
        after = slot if b == 255 else b
        if before != after:
            out.append((slot, after))
    return out


def registry_lookup(raw, key, selector):
    """Hit-only path of the sorted 0x58-byte cache. No allocation or symbol interning."""
    if not 1 <= selector <= 10:
        raise ValueError('selector must be 1..10')
    rows = list(struct.iter_unpack('<11Q', raw))
    keys = [r[0] for r in rows]
    if keys != sorted(set(keys)):
        raise ValueError('cache keys are not strictly increasing')
    i = bisect_left(keys, key)
    if i == len(keys) or keys[i] != key:
        raise KeyError(key)
    return rows[i][selector]


if __name__ == '__main__':
    print('Five-band export for levels 1..20:', [named_five_band(i) for i in range(1, 21)])
