#!/usr/bin/env python3
from __future__ import annotations
import json, math
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(HERE))
import reimpl_weakfoot_consistency_v2 as model

def main():
    oracle=model.load_oracle(); rows=oracle['pos_slot_penalty_0x0175C030']
    exact=sum(model.observed_position_penalty(r['mask'],r['sum_minus_10'],oracle)==r['penalty'] for r in rows)
    synthetic=oracle['ca_solver_0x017590D0_synthetic']
    suites={}
    for r in synthetic: suites[r['suite']]=suites.get(r['suite'],0)+1
    live=json.loads((ROOT/'captures/wave1/live_players_native_ca_oracle_2000.json').read_text(encoding='utf-8'))['rows']
    errors=[int(r['native_0x017590D0_rca'])-int(r['stored_ca']) for r in live]
    abs_e=[abs(x) for x in errors]
    stats=model.corpus_stats()
    # Branch transcription exhaustive input sweep, separate from match validation.
    branch=[model.local_consistency_branch(x,b) for x in range(101) for b in (False,True)]
    out={"schema":"w1-09-verification/1","evidence_level":"mixed: native oracle data + inherited static evidence; no live game writes/hooks",
         "position_slot_penalty":{"tested":len(rows),"exact_predictions":exact,"match_ratio":exact/len(rows),"max_error":0 if exact==len(rows) else None,
                                  "method":"lookup over the observed oracle domain; no generalized formula claimed","unique_input_pairs":len({(r['mask'],r['sum_minus_10']) for r in rows})},
         "ca_solver_0x017590D0_synthetic":{"cases":len(synthetic),"suite_counts":suites,"native_rca_min":min(r['native_rca'] for r in synthetic),"native_rca_max":max(r['native_rca'] for r in synthetic),
                  "interpretation":"native output field is named native_rca; returned values include 61..200, consistent with RCA-scale output rather than a bool/foot-rating return. Input is synthetic; this is not a person69 live ABI test."},
         "live_2000":{"samples":len(live),"mae_native_rca_vs_stored_ca":round(sum(abs_e)/len(abs_e),6),"max_abs_error":max(abs_e),"exact_matches":sum(x==0 for x in errors),"within_2":sum(x<=2 for x in abs_e),"warning":"stored CA is not an oracle target-equivalent for best-position RCA; metrics are descriptive only."},
         "corpus_12815":stats,
         "consistency_branch":{"input_cases":len(branch),"range":[0,100],"branch_modes":2,"scope":"local adjustment transcription only; no match effect validated"},
         "gaps":{"person69_abi":"Not independently re-disassembled here; prior T36 report states person69+0x08..0x16 pos15 and +0x17..0x4C attrs54. Native synthetic sweep does not establish this ABI.",
                 "consistency_important_pressure":"match consumer / initialization chain unresolved; previous T37 evidence identifies 0x2550CE0 direct callers 0x2520E40 and 0x2561CB0, and candidate 0x344E820, but not match semantics.",
                 "training_write_targets":"daily write routine for pos15 and height+0x22E not resolved; no defensible hardware-write RVA. Wave3 must locate writer dynamically.",
                 "training_action_candidates":["0x03BA9630","0x03BA9640","0x03BA9710","0x03BA97E0"],
                 "safety":"No debugger, remote SSH, process interaction, breakpoint, or memory write performed."}}
    out['all_checks_pass']= exact==len(rows) and len(live)==2000 and stats['players']==12815
    (HERE/'verification.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    print(json.dumps(out,indent=2,ensure_ascii=False))
    return 0 if out['all_checks_pass'] else 1
if __name__=='__main__': raise SystemExit(main())
