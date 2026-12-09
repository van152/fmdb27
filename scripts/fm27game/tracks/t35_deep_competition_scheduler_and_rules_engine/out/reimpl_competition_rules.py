"""Evidence-bounded FM27 competition-rule reference implementation.

Only directly documented T26 findings are presented as recovered game logic.
Unresolved ranking/scheduling/qualification behavior is deliberately not guessed.
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import Iterable, Optional

BUILD = 26797085
GRM_GLOBAL_RVA = 0x586B6B0
GRM_VTABLE_RVA = 0x4E19468


def registration_window_open(manager_state_0x29a: int) -> bool:
    """GAME_RULE_GROUP_MANAGER vfunc[17], RVA 0xE64600."""
    return manager_state_0x29a == 2


def foreign_rule_class(rule_version: int, flag_0x5879198: int) -> Optional[int]:
    """Partially recovered vfunc[20], RVA 0xE64800.

    For version >= 0x604, observed code computes 4 - d, where
    d = ((flag & 0xfe) == 2) OR (flag == 1). Older versions call virtual
    predicates and cannot be reproduced by this function.
    """
    if rule_version < 0x604:
        return None
    flag = flag_0x5879198 & 0xFF
    d = int(((flag & 0xFE) == 2) or (flag == 1))
    return 4 - d


def eu_quota_gate(resolver_result: bool, flag_0x58791d0: int) -> bool:
    """vfunc[21], RVA 0xE64F60: result XOR (flag XOR 1), Boolean domain."""
    if flag_0x58791d0 not in (0, 1):
        raise ValueError("flag must be a byte-valued Boolean (0 or 1)")
    return bool(resolver_result) ^ bool(flag_0x58791d0 ^ 1)


def registration_context_gate(state_0x29a: int, flag_0x58791d0: int) -> bool:
    """vfunc[20], RVA 0xE648A0: state==1 && global flag==1."""
    return state_0x29a == 1 and flag_0x58791d0 == 1


def flag_equals_two(flag: int) -> bool:
    """vfunc[26], RVA 0xE648E0."""
    return flag == 2


@dataclass(frozen=True)
class TeamSeason:
    """Minimal standings row; used only as a transparent generic comparator."""
    team_id: str
    points: int
    goal_difference: int
    goals_for: int
    head_to_head_points: Optional[int] = None


def rank_by_explicit_criteria(rows: Iterable[TeamSeason], criteria: tuple[str, ...]) -> list[TeamSeason]:
    """Stable generic ranking; NOT asserted to be the game's full tie-break chain.

    Supported keys are points, head_to_head_points, goal_difference, goals_for.
    Callers must pass the competition's known criteria explicitly. Equal rows keep
    input order, matching Python's stable sort, not a claimed FM tie-break rule.
    """
    valid = {"points", "head_to_head_points", "goal_difference", "goals_for"}
    if not criteria or any(k not in valid for k in criteria):
        raise ValueError("criteria must be a non-empty tuple of supported field names")
    def key(row: TeamSeason):
        vals = []
        for name in criteria:
            value = getattr(row, name)
            # Missing H2H data must not silently compare as real zero.
            if value is None:
                raise ValueError(f"missing {name} for team {row.team_id}")
            vals.append(-value)
        return tuple(vals)
    return sorted(rows, key=key)
