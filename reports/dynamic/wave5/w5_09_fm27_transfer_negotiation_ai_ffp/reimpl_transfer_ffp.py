"""FM27 build 26797085. Offline business-rule replay on resolved native inputs."""
from pathlib import Path
import sys

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
sys.dont_write_bytecode = True
sys.path[:0] = [str(ROOT/'wave4/w4_02_fm27_winter_transfer_ai_contracts'), str(ROOT/'wave3/w3_a6_finance_ffp_dynamic_rep_46day')]
from reimpl_transfer_ai import asking_price_rule, squad_mask_requirement, clause_wage_threshold
from reimpl_finance_rep_v2 import budget_conversion_ratio, budget_post_gate, sponsorship_share


def negotiability(offer_status):
    """RVA 0x3E09210. None represents a failed lookup or unresolved inputs."""
    return 0 if offer_status is None else 2 - int(offer_status == 1)


def ai_walked_away(records, person):
    """RVA 0x3E2A370. Records are in native vector order, after identity resolution."""
    for kind, owner, flags in reversed(records):
        if kind == 3 and owner == person:
            return 1 + int(bool(flags & 4))
    return 0


def player_sales_ffp(club_resolved, finance_eligible, regulations):
    """RVA 0x3E0E8C0. Each resolved regulation supplies u8@+0x0C, i8@+0x02, u32@+0x10."""
    if not club_resolved:
        return 0
    if finance_eligible:
        for flags, count_signed, mask in regulations:
            if flags & 0x10 or (count_signed > 0 and ((mask & 0x333A9) == 1 or (mask & 0x331B7) == 0x27)):
                return 2
    return 1


def transfer_budget_tail(finance_byte):
    """RVA 0x3E10EDD, after all eligibility tests have passed."""
    if not 0 <= finance_byte <= 255:
        raise ValueError('finance_byte must be u8')
    return 1 + int(finance_byte == 0)


if __name__ == '__main__':
    print('offer status 1 ->', negotiability(1))
    print('AI walk-away record flag 4 ->', ai_walked_away([(3, 42, 4)], 42))
    print('player sales regulation mask 0x27 ->', player_sales_ffp(True, True, [(0, 1, 0x27)]))
