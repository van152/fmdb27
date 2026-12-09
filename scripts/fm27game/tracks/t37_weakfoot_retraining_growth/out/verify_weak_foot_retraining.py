#!/usr/bin/env python3
"""Validate saved T36 evidence, including fresh live full-roster outputs."""
from __future__ import annotations
import json
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]


def main():
    checks=[]
    def add(name, ok, details): checks.append({"name":name,"pass":bool(ok),"details":details})
    ca=json.loads((HERE/'live_ca_verify.json').read_text(encoding='utf-8'))
    foot=json.loads((HERE/'live_foot_sensitivity.json').read_text(encoding='utf-8'))
    evidence=json.loads((HERE/'weak_foot_retraining_evidence.json').read_text(encoding='utf-8'))
    add("prior read-only full-roster RCA evidence validates", ca['source']['mode']=='live-read-only' and ca['player_count']==32886,
        {"pid":ca['source']['pid'],"profile":ca['source']['profile'],"players":ca['player_count'],"raw_count":ca['source']['players_array']['raw_count'],"mae":ca['overall']['mae'],"rmse":ca['overall']['rmse'],"within_2_ratio":ca['overall']['within_2_ratio']})
    add("full-roster native-equivalent one-point foot sensitivity", foot['players_read']==32886 and foot['players_with_best_position']==32886,
        {"players":foot['players_read'],"left_tested":foot['summary']['left']['tested'],"left_histogram":foot['left_foot_ca_delta_histogram'],"right_tested":foot['summary']['right']['tested'],"right_histogram":foot['right_foot_ca_delta_histogram']})
    add("foot-weight instructions and fallback selection documented", evidence['weak_foot_ca']['live_weight_records']['all_available_left_right_weight_bytes_zero'] and len(evidence['weak_foot_ca']['solver_rvas'])==3,
        {"rvas":evidence['weak_foot_ca']['solver_rvas'],"slot_range":evidence['weak_foot_ca']['disassembly']['weight_lookup'],"available_live_position_records":evidence['weak_foot_ca']['live_weight_records']['available_positions']})
    import sys
    sys.path.insert(0,str(HERE))
    import reimpl_weak_foot_retraining as engine
    scale_ok=all(1<=engine.foot_raw_to_20(x)<=20 for x in range(1,101)) and engine.foot_raw_to_20(100)==20
    add("raw foot 1..100 to display 1..20 clamp",scale_ok,{"raw_1":engine.foot_raw_to_20(1),"raw_100":engine.foot_raw_to_20(100),"formula":"(raw*0x6667+0xCCCE)>>17, clamp 1..20"})
    add("RTTI and action/height-table candidates searched", len(evidence['position_retraining_search']['relevant_rtti'])>=4,
        {"rtti":evidence['position_retraining_search']['relevant_rtti'],"dll_string_search":evidence['position_retraining_search']['dll_strings']})
    add("position-training daily gain/decay formula recovered", False,
        "Relevant action/handler RTTI found, but inspected functions are event/serialization/UI paths; exact proficiency update and age/Versatility multipliers remain unproved.")
    add("15-20 height/weight growth formula recovered", False,
        "Height field and height-table RTTI identified, but no longitudinal body data or verified native growth update routine/formula was recovered.")
    all_pass=all(c['pass'] for c in checks)
    out={"schema":"t37-weakfoot-retraining-verification/1","all_pass":all_pass,"checks":checks,
         "summary":{"checks":len(checks),"passed":sum(c['pass'] for c in checks),"failed_or_unverified":sum(not c['pass'] for c in checks),"players_in_prior_live_evidence":ca['player_count'],"status":"partial: prior full-roster CA and foot sensitivity validated; retraining/body-growth equations unresolved"},
         "metrics":{"ca_vs_stored":{"players":ca['player_count'],"mae":ca['overall']['mae'],"rmse":ca['overall']['rmse'],"within_2_ratio":ca['overall']['within_2_ratio']},"left_foot_plus_one":{"tested":foot['summary']['left']['tested'],"histogram":foot['left_foot_ca_delta_histogram'],"mae_ca_delta":sum(int(k)*v for k,v in foot['left_foot_ca_delta_histogram'].items())/foot['summary']['left']['tested'],"max_abs_ca_delta":max(abs(int(k)) for k in foot['left_foot_ca_delta_histogram'])},"right_foot_plus_one":{"tested":foot['summary']['right']['tested'],"histogram":foot['right_foot_ca_delta_histogram'],"mae_ca_delta":sum(int(k)*v for k,v in foot['right_foot_ca_delta_histogram'].items())/foot['summary']['right']['tested'],"max_abs_ca_delta":max(abs(int(k)) for k in foot['right_foot_ca_delta_histogram'])},"position_retraining_daily_gain_decay":"unresolved","height_weight_growth_ages_15_20":"unresolved"}}
    (HERE/'verify_result.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    print(json.dumps(out,indent=2,ensure_ascii=False))
    return 0 if all_pass else 1
if __name__=='__main__': raise SystemExit(main())
