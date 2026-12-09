"""FM27 property IDs and explicitly parameterized scenario models."""
from fractions import Fraction


COEFFICIENT_KEYS = {
    'coefficient_points_for_win': 0x4350776E,
    'coefficient_points_for_draw': 0x43506472,
    'coefficient_points_for_stage_achievement': 0x43507361,
}


def season_replay(seasons, *, window):
    """Average points across all supplied entrants, then sum the active window."""
    if type(window) is not int or window < 1:
        raise ValueError('positive integer window required')
    annual = []
    totals = []
    for entrants in seasons:
        points = tuple(map(Fraction, entrants))
        if not points:
            raise ValueError('missing entrant denominator')
        annual.append(sum(points) / len(points))
        totals.append(sum(annual[-window:]))
    return totals


def permit_band(points, *, hearing_min, automatic_min):
    """Classify a supplied points total under supplied scenario thresholds."""
    if any(type(x) is not int for x in (points, hearing_min, automatic_min)):
        raise ValueError('integer points and thresholds required')
    if points < 0 or not 0 <= hearing_min < automatic_min:
        raise ValueError('invalid points or thresholds')
    if points >= automatic_min:
        return 'automatic'
    if points >= hearing_min:
        return 'hearing'
    return 'below'
