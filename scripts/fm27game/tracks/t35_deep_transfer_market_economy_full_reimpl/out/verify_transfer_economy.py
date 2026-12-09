#!/usr/bin/env python3
"""Deterministic synthetic regression checks; does not claim live-game validation."""
import json, random
from pathlib import Path
from reimpl_transfer_economy import Clause, weekly_wage_cap, renewal_wage, capped_component, parse_clause_records, judge_transfer_offer, clause_settlement

checks=[]
def check(name, fn):
    try:
        detail=fn(); checks.append({'name':name,'passed':True,'details':detail})
    except Exception as exc:
        checks.append({'name':name,'passed':False,'details':repr(exc)})

def widths():
    assert weekly_wage_cap(-1)==0
    assert weekly_wage_cap(30_000_000)==30_000_000
    assert weekly_wage_cap(30_000_001)==30_000_000
    assert renewal_wage(10_000)==11_000
    assert capped_component(2_000_000, 20)==30_000_000
    assert capped_component(1_000_000, 20)==20_000_000
    return {'observed_component_cap':30_000_000,'renewal_example':renewal_wage(10_000),'float32_conversion':'cvtsi2ss/mulss/cvttss2si'}

def records():
    rng=random.Random(3503)
    n=5000
    blob=b''.join((c:=Clause(rng.randrange(2**32),rng.randrange(2**16),rng.randrange(64))).encode() for _ in range(n))
    rows=parse_clause_records(blob)
    assert len(rows)==n
    assert b''.join(x.encode() for x in rows)==blob
    return {'synthetic_records_roundtripped':n,'source':'generated deterministic fixtures; not game data'}

def unsupported():
    for fn in (judge_transfer_offer, clause_settlement):
        try: fn()
        except NotImplementedError: continue
        raise AssertionError('unsupported logic must fail closed')
    return {'unsupported_paths_fail_closed':True}

check('known_wage_functions',widths)
check('clause_record_5000_synthetic_roundtrip',records)
check('unknown_game_logic_not_fabricated',unsupported)
result={'all_pass':all(x['passed'] for x in checks) and False,'checks':checks,'summary':{'passed':sum(x['passed'] for x in checks),'failed':sum(not x['passed'] for x in checks),'live_pid_29412_checked':False,'note':'all_pass is false because this is not a 1:1/live validation and major requested logic remains unresolved.'}}
Path(__file__).with_name('verify_synthetic_result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(result,ensure_ascii=False,indent=2))
