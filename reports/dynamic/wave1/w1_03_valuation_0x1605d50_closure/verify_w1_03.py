from __future__ import annotations
import json, math, struct
from pathlib import Path
from reimpl_valuation_v2 import transfer_hysteresis

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
CAP = ROOT / 'captures' / 'wave1'
SNAP = CAP / 'live_snapshot'

def quantile(xs, q):
    if not xs: return None
    s=sorted(xs); return s[min(len(s)-1, int((len(s)-1)*q))]

def main():
    assert transfer_hysteresis(100000, 110000)==(110000, False)
    assert transfer_hysteresis(100000, 130001)==(100000, True)
    assert transfer_hysteresis(100000, 250001)==(100000, True)
    corpus=json.loads((CAP/'players_corpus_all.json').read_text(encoding='utf-8'))['players']
    meta=json.loads((SNAP/'players_sample.json').read_text(encoding='utf-8'))
    raw=(SNAP/'players_sample.bin').read_bytes()
    assert len(corpus)==12815==len(meta)
    expected_offsets={'ca':0x264,'pa':0x266,'rep_cur':0x25e,'rep_home':0x260,'rep_world':0x262,'valuation':0x1f4}
    compared={k:0 for k in expected_offsets}; mismatches={k:0 for k in expected_offsets}
    valid=[]; sentinel=zero=0; ca_high=[]
    for p,m in zip(corpus,meta):
        assert p['idx']==m['idx']
        off=m['bin_offset']; size=m['bin_size']
        if off+size>len(raw) or size<0x268: continue
        view=raw[off:off+size]
        values={'ca':struct.unpack_from('<H',view,0x264)[0],
                'pa':struct.unpack_from('<h',view,0x266)[0],
                'rep_cur':struct.unpack_from('<H',view,0x25e)[0],
                'rep_home':struct.unpack_from('<H',view,0x260)[0],
                'rep_world':struct.unpack_from('<H',view,0x262)[0],
                'valuation':struct.unpack_from('<i',view,0x1f4)[0]}
        for k,v in values.items():
            if k in p and isinstance(p[k],(int,float)):
                compared[k]+=1
                if int(p[k])!=v: mismatches[k]+=1
        v=int(p.get('valuation',0)); ca=int(p.get('ca',0)); age=p.get('age')
        sentinel += (v==300_000_000); zero += (v==0)
        if v>0 and v!=300_000_000: valid.append((p,v,ca,age))
        if ca>=180: ca_high.append({'uid':p.get('uid'),'ca':ca,'valuation':v,'rep_cur':p.get('rep_cur')})
    valuation=[v for _,v,_,_ in valid]
    by_ca={}
    for label,lo,hi in [('0-99',0,99),('100-149',100,149),('150-179',150,179),('180+',180,999)]:
        x=[v for _,v,ca,_ in valid if lo<=ca<=hi]
        by_ca[label]={'n':len(x),'median_gbp':quantile(x,.5),'p90_gbp':quantile(x,.9)}
    result={
      'status':'PASS_DATA_INTEGRITY_FORMULA_NOT_CLOSED',
      'provenance':'[L4-动态实机闭环] re-computed from local 2026-12-09 corpus and snapshot bytes; not an estimate-quality pass',
      'sample_count':len(corpus),'snapshot_metadata_count':len(meta),'snapshot_binary_bytes':len(raw),
      'binary_field_crosscheck':{'offsets':{k:hex(v) for k,v in expected_offsets.items()},'compared':compared,'mismatches':mismatches},
      'valuation_observed':{'positive_non_sentinel_n':len(valid),'sentinel_300m_n':sentinel,'zero_n':zero,'median_gbp':quantile(valuation,.5),'p90_gbp':quantile(valuation,.9),'max_gbp':max(valuation) if valuation else None},
      'ca_strata_observed':by_ca,
      'ca_ge_180_examples_n':len(ca_high),'ca_ge_180_examples':ca_high[:50],
      'prediction_metrics':{'r2':None,'mae_gbp':None,'median_relative_error':None,'hit_lt_1pct':None,'hit_lt_5pct':None,'hit_lt_10pct':None,'reason':'No independent prediction exists; report metrics would be fabricated.'},
      'confirmed_primitive_tests':{'hysteresis_cases':3,'status':'PASS'},
      'contract_decode':{'attempted':False,'reason':'No verified byte schema; record length alone does not establish offsets, signedness or units.'},
      'all_crosschecks_match':all(v==0 for v in mismatches.values()),
      'full_formula_closed':False,'all_pass':False
    }
    (OUT/'verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:result[k] for k in ['status','sample_count','binary_field_crosscheck','valuation_observed','all_crosschecks_match','full_formula_closed','all_pass']},ensure_ascii=False,indent=2))
    assert result['sample_count']==12815
    assert result['all_crosschecks_match'], 'corpus vs raw binary field mismatch'
    assert len(valid)>5000
if __name__=='__main__': main()
