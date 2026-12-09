"""Small instruction-limited FM helpers; no unsupported full financial model."""

def s8(value):
    value = int(value) & 0xff
    return value - 256 if value & 0x80 else value


def trunc_div(n, d):
    if not d:
        raise ZeroDivisionError
    q = abs(int(n)) // abs(int(d))
    return -q if (n < 0) ^ (d < 0) else q


def shortest_days(context_byte, longest):
    return trunc_div(s8(context_byte) * int(longest), 100) & 0xffff


def club_team_pointer_chain(club_bytes):
    """Return raw pointer at club+0x18; next team+0xA8 read requires process memory."""
    if len(club_bytes) < 0x20:
        raise ValueError('club record shorter than +0x20')
    return int.from_bytes(club_bytes[0x18:0x20], 'little')


def roi(*args, **kwargs):
    raise NotImplementedError('ROI requires the evidence-defined context and is not closed')
