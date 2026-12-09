"""Conservative, evidence-preserving helpers for Wave1 outputs.

No game formula is inferred here: native RCA and stored CA are distinct fields.
"""
from math import sqrt

def error_metrics(predicted, observed):
    """Compute paired numeric error metrics; rejects unequal/empty vectors."""
    p=list(predicted); y=list(observed)
    if len(p)!=len(y) or not p:
        raise ValueError('paired non-empty vectors required')
    e=[float(a)-float(b) for a,b in zip(p,y)]
    n=len(e)
    return {'N':n,'MAE':sum(abs(x) for x in e)/n,'RMSE':sqrt(sum(x*x for x in e)/n),'max_abs_err':max(map(abs,e)),'exact_match':sum(x==0 for x in e),'within_1pct':sum(abs(x)<=max(abs(float(b))*0.01,1e-12) for x,b in zip(e,y))}

def native_record(row):
    """Keep captured API results semantically separate; do not reinterpret as CA."""
    return {'uid':row['uid'],'stored_ca':row.get('stored_ca'),'stored_pa':row.get('stored_pa'),
            'native_0x017590D0_rca':row.get('native_0x017590D0_rca'),
            'native_0x0175CC50_best_rca':row.get('native_0x0175CC50_best_rca'),
            'best_pos_idx':row.get('best_pos_idx')}
