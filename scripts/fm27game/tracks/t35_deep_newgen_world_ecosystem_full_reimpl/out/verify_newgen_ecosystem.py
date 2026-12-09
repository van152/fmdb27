#!/usr/bin/env python3
"""Reproducible static/marginal verification; does not claim live validation."""
import json, math, subprocess, sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import reimpl_newgen_ecosystem as sim
checks=[]
def check(name, ok, evidence): checks.append({"name":name,"pass":bool(ok),"evidence":evidence})

ref=sim.observed()
check("observed_cohort_n",ref["n"]==9133,str(ref["n"]))
check("observed_pa_tail",ref["pa_ge_150"]==263,f"{ref['pa_ge_150']}/{ref['n']}")
check("verified_intake_predicates",sim.intake_trigger(1,1,182,7) and not sim.intake_trigger(1,1,182,6),"flag/doy/month predicates")
check("verified_template_arithmetic",sim.valid_template(100000,120000) and not sim.valid_template(100000,130001) and sim.per_position_count(100000,120000)==20000,"bounds and difference in thousandths")
rows=sim.simulate(10000,seed=35)
pa_mean=sum(r['pa'] for r in rows)/len(rows); ca_mean=sum(r['ca'] for r in rows)/len(rows)
tail=sum(r['pa']>=150 for r in rows)
check("surrogate_10k_deterministic",len(rows)==10000 and rows==sim.simulate(10000,seed=35),"seed=35 repeatable; surrogate only")
check("surrogate_basic_domain",all(15<=r['age']<=18 and 1<=r['ca']<=151 and r['ca']<=r['pa']<=189 and 0<=r['personality']<=20 for r in rows),"synthetic record bounds")
result={"all_pass":all(c['pass'] for c in checks),"checks":checks,"summary":{"checks_passed":sum(c['pass'] for c in checks),"checks_total":len(checks),"live_available":False,"live_reason":"This execution environment has no Windows Win32 process-memory channel; PID 29412 was not accessed.","observed_reference":{"cohort_n":ref['n'],"ca_mean":ref['ca_mean'],"pa_mean":ref['pa_mean'],"PA_ge_150":ref['pa_ge_150']},"surrogate_10k":{"CA_mean":round(ca_mean,3),"PA_mean":round(pa_mean,3),"PA_ge_150":tail},"ks_tests":"NOT_RUN: individual observed records/raw empirical CDF were not available in the checked-in evidence"},"scope":"Static arithmetic and reproducible surrogate checks only; all_pass does not imply engine fidelity or live validation."}
(HERE/'verify_result.json').write_text(json.dumps(result,indent=2)+"\n",encoding='utf-8')
print(json.dumps(result,indent=2))
