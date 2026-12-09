"""Pure arithmetic for the identified FM24/FM27 blocks. Inputs are engine values."""
from struct import pack, unpack

TIERS = (9000, 7500, 6000, 0)
WEIGHTS = (1.375, 1.275, 1.175, 1.075)
PPM_PAIRS = ((0,1),(0,2),(0,52),(1,2),(1,52),(2,52),(3,31),(3,33),(3,40),(4,54),(4,33),(5,33),(6,7),(6,43),(6,47),(7,25),(8,56),(8,24),(9,10),(12,52),(13,54),(13,18),(31,33),(32,52),(60,52),(63,52),(45,56),(37,38),(51,52),(36,56),(39,34),(19,5),(19,13),(24,42),(27,52),(39,57),(39,58),(39,1),(39,0),(58,1),(57,0))
RESTRICTED_ALLOWED = frozenset((16,17,30,32,34,36,41,45,48,49,55))


def f32(value):
    return unpack('<f', pack('<f', value))[0]


def trunc_div(a, b):
    return a // b if a >= 0 else -((-a) // b)


def clamp(value):
    return max(-100, min(100, value))


def support_grade(score):
    if not -128 <= score <= 127:
        raise ValueError('signed byte required')
    return 1 + sum(score >= low for low in (-70,-40,-20,21,41,71))


def support_score(groups, bonus=0, penalty=0):
    """Four tier vectors of member scores (None for a skipped vector slot)."""
    if len(groups) != 4:
        raise ValueError('four hierarchy vectors required')
    contributions = []
    for entries, weight in zip(groups, WEIGHTS):
        if entries:
            total = sum(value for value in entries if value is not None)
            mean = trunc_div(total, len(entries))
            contributions.append(clamp(int(f32(mean * f32(weight)))))
    base = trunc_div(sum(contributions), len(contributions)) if contributions else 0
    return clamp(base + bonus - penalty)


def would_be_team_leader(score, incumbent_scores):
    """Return bool and optional out-byte for the normal hierarchy vector."""
    if score < 9000:
        return False, None
    occupied = [s for s in incumbent_scores if s is not None]
    count_i8 = ((len(incumbent_scores) + 128) % 256) - 128
    return count_i8 < 3 or any(score > s for s in occupied), all(score > s for s in occupied)


def membership(game, resolved, player_key, groups):
    if game not in ('24','27'):
        raise ValueError('unknown build')
    if not resolved:
        return 0
    for group in groups:
        if group is None:
            continue
        kind, members = group
        if (game == '27' or kind == 4) and player_key in members:
            return 2
    return 1


def group_rule_score(class_code, raw_a, raw_b, raw_c, mode, own_tier, member_tiers):
    """Post-lookup scoring branch. member_tiers includes the subject slot; mark it None.
    Compare absent hierarchy members as -1. Null slots also use None and count in N.
    Requires a found nonempty mentoring group.
    """
    if not member_tiers:
        raise ValueError('membership lookup requires a nonempty vector')
    selector = (class_code - 1) & 255
    term = 60 - selector * 10 if selector < 4 else 20
    q = min(20, trunc_div(term + raw_a + raw_b - raw_c, 4))
    base = 5 * q - 50
    if mode == 0x165:
        base = -base
    if base < 0:
        return base, 0x66 + int(mode == 0x165)
    higher = sum(t is not None and t > own_tier for t in member_tiers)
    half = f32(f32(len(member_tiers)) * 0.5)
    correction = int(f32(f32(f32(half - f32(higher)) * 50.0) / half))
    return trunc_div(base + correction, 2), 0x60


def conflicts(mask, candidate):
    return any((mask >> a & 1 and candidate >> b & 1) or
               (mask >> b & 1 and candidate >> a & 1) for a,b in PPM_PAIRS)


def training_ppm_add(mask, bit, slot_value):
    """FM27 0x16609D0, single-bit candidate, signed AL from vtable slot 0x348."""
    if not 0 <= bit < 64 or not -128 <= slot_value <= 127:
        raise ValueError('invalid bit or virtual getter result')
    candidate = 1 << bit
    if conflicts(mask, candidate) or (slot_value >= 15 and bit not in RESTRICTED_ALLOWED):
        return mask
    return mask | candidate
