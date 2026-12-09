"""Pure arithmetic for the identified scouting paths. No calendar tick is implied."""
from dataclasses import dataclass
from bisect import bisect_right

BANDS = (0, 10, 20, 30, 52, 56, 60, 64, 68, 72, 76, 82, 90)
LABELS = ('-', 'F', 'E', 'D', 'C-', 'C', 'C+', 'B-', 'B', 'B+', 'A-', 'A', 'A+')


def checked(value, low=0, high=100):
    if not isinstance(value, int) or not low <= value <= high:
        raise ValueError(f'expected an integer between {low} and {high}')
    return value


def signed_byte(value):
    return ((value + 128) % 256) - 128


def recommendation_band(score):
    return BANDS[bisect_right(BANDS, checked(score)) - 1]


def recommendation_grade(score):
    return LABELS[bisect_right(BANDS, checked(score)) - 1]


def filter_matches(score, mode, threshold, build):
    """After the context/player guards. threshold is the selected min or max."""
    if build not in ('FM24', 'FM27'):
        raise ValueError(build)
    band = recommendation_band(score)
    checked(threshold)
    if mode == 4:
        return band >= threshold or (build == 'FM24' and threshold == 10)
    return mode == 8 and 10 <= band <= threshold


def fm24_recommendation_from_components(first, second):
    checked(first, -128, 100)
    checked(second, -128, 100)
    if min(first, second) > 0:
        return (first + second) // 2
    return max(0, first, second)


def effective_knowledge(fog, baseline, report=None):
    return max(checked(fog), checked(baseline), 0 if report is None else checked(report))


def knowledge_status(level, mode):
    full = {'CA': 71, 'PA': 100}[mode]
    return int(checked(level) >= 21) + int(level >= full)


def fog_visit(level, baseline, build, context_present=False, service_accepts=False):
    """Returns the byte and whether the record takes the cleanup branch."""
    checked(level)
    checked(baseline)
    if build not in ('FM24', 'FM27'):
        raise ValueError(build)
    if build == 'FM27' and context_present and level <= baseline and service_accepts:
        return level, False
    new = level - 1
    return new & 255, new <= 0 or new < baseline


@dataclass(frozen=True)
class KnowledgeRecord:
    level: int
    secondary: int
    date: int


def delta_update(old, delta, date, update_secondary=False):
    checked(delta, -128, 127)
    primary = min(100, max(1, delta + (old.level if old else 0)))
    secondary = old.secondary if old else 0
    if update_secondary:
        secondary = min(100, max(1, signed_byte(primary + secondary)))
    return KnowledgeRecord(primary, secondary, date)


def stale_divisor(year, day):
    """For modern game dates. day is the low nine bits of the packed game date."""
    checked(year, 1601, 65535)
    checked(day, 0, 511)
    y = year - 1600
    mask = 15 if (year * 23593 & 65535) < 2622 else 3
    serial = 365*y + day + y//4 - y//100 + y//400 - 1 - int((year & mask) == 0)
    return 1 + serial % 7


def stale_visit(record, current_date, numerator, matched=0):
    """One visit to the 40-byte record. None denotes the erase branch."""
    year, day = current_date >> 16, current_date & 511
    age = (year - (record.date >> 16))*365 + day - (record.date & 511)
    if age < 180 or numerator % stale_divisor(year, day):
        return record
    level = max(record.level-1, checked(matched))
    return KnowledgeRecord(min(100, level), record.secondary, record.date) if level > 0 else None
