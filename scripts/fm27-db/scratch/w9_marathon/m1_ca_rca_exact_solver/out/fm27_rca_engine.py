#!/usr/bin/env python3
"""Empirical FM27 CA/RCA proxy model. This is NOT the game's verified CA engine.

The embedded-model source is sibling results.json from the M1 observational
regressions. Input positions order: GK, SW, DL, DC, DR, DM, ML, MC, MR, AML,
AMC, AMR, ST, WBL, WBR. The fitted 14 models exclude SW.
"""
from __future__ import annotations
import argparse, json
from pathlib import Path
from typing import Mapping, Sequence
import numpy as np

POSITION_ORDER = ('GK','SW','DL','DC','DR','DM','ML','MC','MR','AML','AMC','AMR','ST','WBL','WBR')
MODEL_POSITIONS = ('GK','DC','DL','DR','WBL','WBR','DM','MC','ML','MR','AMC','AML','AMR','ST')
ATTRIBUTE_ORDER = ('PDcr','PDdr','PDfn','PDhd','PDls','PDmr','PDmv','PDps','PDpn','PDtk','PDvs','PDhn','PDae','PDca','PDcm','PDkc','PDth','PDan','PDdc','PDoo','PDpt','PDrf','PDft','PDtc','PDlf','PDri','PDfl','PDcs','PDtm','PDwr','PDlt','PDec','PDro','PDtp','PDac','PDfk','PDst','PDsm','PDpc','PDjm','PDld','PDdt','PDbl','PDbr','PDcy','PDag','PDal','PDim','PDij','PDvt','PDnf','PDde','PDcp','PDcc')
_ROOT = Path(__file__).resolve().parent

def _load_model(path=None):
    p=Path(path) if path else _ROOT/'results.json'
    if not p.is_file(): raise FileNotFoundError(f'Empirical coefficients missing: {p}')
    d=json.loads(p.read_text(encoding='utf-8')); models={}; intercepts={}
    for pos in MODEL_POSITIONS:
        for target in ('CA','PA'):
            rec=d['by_position'][pos]['targets'][target]['nnls']
            models[(pos,target)]=np.asarray([rec['weights'][a] for a in ATTRIBUTE_ORDER],dtype=np.float64)
            intercepts[(pos,target)]=float(rec['intercept'])
    return models,intercepts
_WEIGHTS,_INTERCEPTS=_load_model()

def _vector(data, names, label, bounds=None):
    if isinstance(data,Mapping):
        missing=[x for x in names if x not in data]
        if missing: raise ValueError(f'{label} missing keys: {missing}')
        arr=np.asarray([data[x] for x in names],dtype=np.float64)
    else:
        arr=np.asarray(data,dtype=np.float64)
        if arr.shape!=(len(names),): raise ValueError(f'{label} must have exactly {len(names)} entries')
    if not np.isfinite(arr).all(): raise ValueError(f'{label} values must be finite')
    if bounds and ((arr<bounds[0]).any() or (arr>bounds[1]).any()): raise ValueError(f'{label} values must be in {bounds}')
    return arr

def estimate_player(attributes, positions, target='CA'):
    """Return 14 position-specific nonnegative-regression estimates and best listed position.

    target='CA' or 'PA'. Model scores are empirical linear proxies. Recommendation
    uses strongest supplied position rating; model estimate is a tie-break only.
    """
    target=target.upper()
    if target not in ('CA','PA'): raise ValueError("target must be 'CA' or 'PA'")
    x=_vector(attributes,ATTRIBUTE_ORDER,'attributes',(0,20))
    p=_vector(positions,POSITION_ORDER,'positions',(0,20))
    estimates={pos:float(x@_WEIGHTS[(pos,target)]+_INTERCEPTS[(pos,target)]) for pos in MODEL_POSITIONS}
    bestscore=max(p); tied=[POSITION_ORDER[i] for i,v in enumerate(p) if v==bestscore]
    eligible=[z for z in tied if z in estimates]
    recommended=max(eligible,key=lambda z:estimates[z]) if eligible else None
    marginal={pos:{a:float(v) for a,v in zip(ATTRIBUTE_ORDER,_WEIGHTS[(pos,target)])} for pos in MODEL_POSITIONS}
    return {'target':target,'target_semantics':'PA is only a PA regression proxy, not a verified RCA calculation' if target=='PA' else 'CA observational proxy',
            'position_estimates':estimates,'recommended_position':recommended,
            'recommendation_rule':'highest input position proficiency among modeled positions; estimate breaks ties',
            'unmodeled_SW_position_score':float(p[1]),'SW_model_available':False,
            'attribute_plus1_marginal_ca_proxy':marginal,
            'model_caveat':'Observational NNLS regression, trained on database rows; not the verified FM27 engine formula.'}

def attribute_value_efficiency(attributes, target='CA'):
    """Return predicted target change per +1 attribute point (not training CA cost)."""
    target=target.upper()
    if target not in ('CA','PA'): raise ValueError("target must be 'CA' or 'PA'")
    _vector(attributes,ATTRIBUTE_ORDER,'attributes',(0,20))
    return {p:{a:float(v) for a,v in zip(ATTRIBUTE_ORDER,_WEIGHTS[(p,target)])} for p in MODEL_POSITIONS}

def evaluate_batch(attributes, positions, target='CA', chunk_size=50000):
    """Vectorized evaluation. Arrays are (N,54) and (N,15), returns (N,14) estimates."""
    target=target.upper()
    if target not in ('CA','PA'): raise ValueError("target must be CA or PA")
    x=np.asarray(attributes,dtype=np.float64); p=np.asarray(positions,dtype=np.float64)
    if x.ndim!=2 or x.shape[1]!=54 or p.shape!=(len(x),15): raise ValueError('expected attributes (N,54), positions (N,15)')
    if not np.isfinite(x).all() or not np.isfinite(p).all() or (x<0).any() or (x>20).any() or (p<0).any() or (p>20).any(): raise ValueError('values must be finite and in [0,20]')
    out=np.empty((len(x),14),dtype=np.float32)
    for i,pos in enumerate(MODEL_POSITIONS): out[:,i]=(x@_WEIGHTS[(pos,target)]+_INTERCEPTS[(pos,target)]).astype(np.float32)
    return {'positions':MODEL_POSITIONS,'estimates':out,'best_modeled_position':np.asarray(MODEL_POSITIONS,dtype=object)[out.argmax(axis=1)],'target':target,
            'model_caveat':'Empirical proxy; not the verified game engine.'}

def _selftest():
    assert len(ATTRIBUTE_ORDER)==54 and len(POSITION_ORDER)==15 and len(MODEL_POSITIONS)==14
    a={k:10 for k in ATTRIBUTE_ORDER}; p={k:0 for k in POSITION_ORDER}; p['GK']=20
    r=estimate_player(a,p); assert len(r['position_estimates'])==14 and r['recommended_position']=='GK'
    d=attribute_value_efficiency(a); assert len(d['ST'])==54
    b=evaluate_batch(np.full((2,54),10),np.tile(np.array([20]+[0]*14),(2,1)))
    assert b['estimates'].shape==(2,14) and np.allclose(b['estimates'][0],b['estimates'][1])
    try: estimate_player([0]*53,[0]*15); raise AssertionError('invalid shape accepted')
    except ValueError: pass
    print('selftest OK: 14 positions × 54 attrs, 15-pos input, recommendation, marginal effects, batch, validation')

def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--selftest',action='store_true'); a=ap.parse_args()
    if a.selftest: _selftest(); return 0
    print('Use as a module: estimate_player(), attribute_value_efficiency(), evaluate_batch(). Run --selftest for checks.'); return 0
if __name__=='__main__': raise SystemExit(main())
