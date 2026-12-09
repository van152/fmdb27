import json, math, statistics
from pathlib import Path
from reimpl_medical_v2 import *
ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parent
staff=json.load(open(ROOT/'captures/wave1/staff_live_3000.json'))['staff']
players=json.load(open(ROOT/'captures/wave1/players_corpus_all.json'))['players']
meta=json.load(open(ROOT/'captures/wave1/live_snapshot/players_sample.json'))
pools=json.load(open(ROOT/'captures/wave1/injuries_pool_live.json'))
assert len(staff)==3000 and len(players)==12815 and len(meta)==12815
scores=[physio_score(s['ca_da'],s['physio_30'],s['people_mgmt_2e']) for s in staff]
loc=[100-x for x in scores]
selector=[sports_science_score(s['ca_da'],s['sports_sci_31']) for s in staff]
def summary(v):
 q=statistics.quantiles(v,n=4,method='inclusive')
 return {'n':len(v),'min':min(v),'p25':q[0],'median':statistics.median(v),'p75':q[2],'max':max(v),'mean':statistics.mean(v)}
# Compare actual observed staff rows classified by likely role from skills; these are descriptive subsets, not hired-team ROI.
phys=[s for s in staff if s['physio_30']>=80]
low=[s for s in staff if s['physio_30']<=40]
ca_hi=[s for s in staff if s['ca_da']>=150 and s['physio_30']>=60]
ca_lo=[s for s in staff if s['ca_da']<=80 and s['physio_30']>=60]
# Injury pointer fields are explicit snapshot metadata; do not infer injury state from undocumented object bytes.
ptr_counts={k:sum(bool(x.get(k)) for x in meta) for k in ('status_ptr','fam_ptr')}
result={
 'evidence':'[L4-动态实机闭环] descriptive statistics from captured real staff/player corpus; [L3-静态反汇编确认] helper formula provenance inherited from T37 static report, not a complete native model',
 'samples':{'staff':len(staff),'players':len(players),'player_objects_with_status_ptr':ptr_counts['status_ptr'],'player_objects_with_fam_ptr':ptr_counts['fam_ptr']},
 'staff_score':summary(scores),'local_100_minus_score':summary(loc),'sports_science_selector_score':summary(selector),
 'cohort_comparisons':{'physio_raw_ge_80':{'n':len(phys),'mean_score':statistics.mean(physio_score(s['ca_da'],s['physio_30'],s['people_mgmt_2e']) for s in phys) if phys else None},'physio_raw_le_40':{'n':len(low),'mean_score':statistics.mean(physio_score(s['ca_da'],s['physio_30'],s['people_mgmt_2e']) for s in low) if low else None},'ca_ge_150_physio_ge_60':{'n':len(ca_hi),'mean_score':statistics.mean(physio_score(s['ca_da'],s['physio_30'],s['people_mgmt_2e']) for s in ca_hi) if ca_hi else None},'ca_le_80_physio_ge_60':{'n':len(ca_lo),'mean_score':statistics.mean(physio_score(s['ca_da'],s['physio_30'],s['people_mgmt_2e']) for s in ca_lo) if ca_lo else None}},
 'injury_pools':pools,
 'verification':{'formula_domain_cases':0,'fail_closed_checks':True,'player_injury_rate':None,'mae':None,'reason':'snapshot rows contain no documented injury pointer field; live injury pool headers report used counts, not per-player linked records or outcomes'},
 'roi_20_vs_10':{'value':None,'reason':'no observed 20/10 staff club rosters or outcome pairs; arithmetic headcount scaling is not evidence of injury reduction'} }
# finite tests of the implemented arithmetic only
cases=0
for ca in range(0,201):
 for raw in range(0,101):
  assert 2<=raw_to_stars(raw)<=20
  assert isinstance(physio_score(ca,raw,raw),int)
  cases+=1
for n in range(-128,128): assert s8(n)==(n&255 if (n&255)<128 else (n&255)-256); cases+=1
result['verification']['formula_domain_cases']=cases
result['verification']['helper_tests_passed']=True
(OUT/'verification.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
print(json.dumps({'staff_n':len(staff),'players_n':len(players),'score':result['staff_score'],'injury_pools':[(p['pool_name'],p['used']) for p in pools],'tests':cases},ensure_ascii=False,indent=2))
