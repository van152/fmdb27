"""Fail-closed interface for FM27 OI/AI counter logic.

Build 26797085. The native numerical consumers and decision rule are not
recovered in this workspace; this module intentionally does not simulate them.
"""

class FormulaNotRecovered(RuntimeError):
    """Raised rather than substituting an invented game formula."""

BUILD = 26797085
KNOWN_OI_ADVICE_TYPES = (
    "ADD_MARKING_OPPOSITION_INSTRUCTION_ADVICE_SUGGESTION",
    "ADD_PRESSING_TRIGGER_OPPOSITION_INSTRUCTION_ADVICE_SUGGESTION",
    "ADD_TACKLING_OPPOSITION_INSTRUCTION_ADVICE_SUGGESTION",
    "ADD_WEAK_FOOT_OPPOSITION_INSTRUCTION_ADVICE_SUGGESTION",
)


def consume_opposition_instruction(*args, **kwargs):
    """Not implemented: the match-engine consumer/multipliers are unresolved."""
    raise FormulaNotRecovered(
        "OI native consumer and modifier composition have not been recovered"
    )


def choose_ai_counter_tactic(*args, **kwargs):
    """Not implemented: no proven pre-match counter-selection rule is available."""
    raise FormulaNotRecovered(
        "AI pre-match selection/mentality/counter decision rule is unresolved"
    )
