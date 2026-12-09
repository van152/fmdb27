#!/usr/bin/env python3
"""Empirical FM27 CA/PA regression by strongest listed position (not engine weights)."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
import sqlite3
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fm27_config as cfg

DB_DEFAULT = cfg.SCRATCH_DIR / 'w8_deep_overnight' / 'o1_full_sqlite_warehouse' / 'out' / 'fm27_warehouse.sqlite'
OUT_DEFAULT = cfg.SCRATCH_DIR / 'w9_marathon' / 'm1_ca_rca_exact_solver' / 'out'
POSITIONS = ['GK','DC','DL','DR','WBL','WBR','DM','MC','ML','MR','AMC','AML','AMR','ST']
ATTRS = ['PDcr','PDdr','PDfn','PDhd','PDls','PDmr','PDmv','PDps','PDpn','PDtk','PDvs','PDhn','PDae','PDca','PDcm','PDkc','PDth','PDan','PDdc','PDoo','PDpt','PDrf','PDft','PDtc','PDlf','PDri','PDfl','PDcs','PDtm','PDwr','PDlt','PDec','PDro','PDtp','PDac','PDfk','PDst','PDsm','PDpc','PDjm','PDld','PDdt','PDbl','PDbr','PDcy','PDag','PDal','PDim','PDij','PDvt','PDnf','PDde','PDcp','PDcc']


def metrics(y, pred):
    e = pred-y
    return {'r2': float(1-np.sum(e*e)/np.sum((y-y.mean())**2)) if np.var(y) else None,
            'mae':float(np.mean(np.abs(e))), 'rmse':float(np.sqrt(np.mean(e*e))),
            'p95_abs_error':float(np.quantile(np.abs(e),.95))}

def fit(x,y,method,alpha=1.0):
    xm=x.mean(axis=0); ym=y.mean(); xc=x-xm; yc=y-ym
    if method=='nnls':
        from scipy.optimize import nnls
        coef=nnls(xc,yc)[0]
    elif method=='ridge':
        coef=np.linalg.solve(xc.T@xc+alpha*np.eye(x.shape[1]), xc.T@yc)
    else:
        coef=np.linalg.lstsq(xc,yc,rcond=None)[0]
    return coef, float(ym-xm@coef)

def cv_metrics(x,y,method,seed=2700):
    n=len(y); rng=np.random.default_rng(seed); ix=rng.permutation(n); folds=np.array_split(ix,5); pred=np.empty(n)
    for test in folds:
        train=np.setdiff1d(ix,test,assume_unique=False)
        c,b=fit(x[train],y[train],method); pred[test]=x[test]@c+b
    return metrics(y,pred)

def load(path):
    con=sqlite3.connect(f'file:{Path(path).as_posix()}?mode=ro',uri=True)
    # CA/PA from canonical basic_people, joined by UID; don't silently fall back to other fields.
    q=f'''SELECT p.uid,{','.join('p."'+v+'"' for v in POSITIONS)},{','.join('p."'+a+'"' for a in ATTRS)},b.CA,b.PA
          FROM player_attributes p JOIN basic_people b ON b.uid=p.uid'''
    rows=con.execute(q).fetchall(); con.close()
    a=np.asarray(rows,dtype=np.float64); npos=len(POSITIONS); pos=a[:,1:1+npos]; x=a[:,1+npos:1+npos+len(ATTRS)]; ca_pa=a[:,-2:]
    valid=np.isfinite(a).all(axis=1)&(ca_pa[:,0]>0)&(ca_pa[:,0]<=200)&(ca_pa[:,1]>=-1)&(ca_pa[:,1]<=200)&(x>=0).all(axis=1)&(x<=20).all(axis=1)&(pos>=0).all(axis=1)&(pos<=20).all(axis=1)
    # A single main position means the unique maximum among the 14 requested positions.
    arg=pos.argmax(axis=1); ties=(pos==pos.max(axis=1,keepdims=True)).sum(axis=1)==1
    return a[:,0].astype(np.int64),pos,x,ca_pa,valid & ties,arg

def run(db,out):
    uids,pos,x,targets,valid,main=load(db); out.mkdir(parents=True,exist_ok=True)
    np.savez_compressed(out/'player_arrays.npz',uid=uids[valid],positions=pos[valid].astype('u1'),attributes=x[valid].astype('u1'),CA=targets[valid,0].astype('i2'),PA=targets[valid,1].astype('i2'),main_position=np.array(POSITIONS)[main[valid]])
    results={'source':str(db),'joined_rows':int(len(uids)),'valid_unique_main_position_rows':int(valid.sum()),'filter':'CA>0; CA/PA in documented ranges; all 14 position scores and 54 attributes 0..20; unique maximum main position; SW excluded','positions':POSITIONS,'attributes':ATTRS,'targets':['CA','PA (proxy target; not an independently defined RCA field)'],'models':['nnls','ridge(alpha=1; raw 0..20 scale)','ols'],'folds':5,'by_position':{}}
    coef_rows=[]
    for pi,pname in enumerate(POSITIONS):
        mask=valid&(main==pi); xx=x[mask]; results['by_position'][pname]={'n':int(mask.sum()),'targets':{}}
        for ti,tname in enumerate(('CA','PA')):
            y=targets[mask,ti]; tresult={}
            for method in ('nnls','ridge','ols'):
                co,b=fit(xx,y,method); tresult[method]={'intercept':b,'cv5':cv_metrics(xx,y,method),'weights':{a:float(v) for a,v in zip(ATTRS,co)}}
                for a,v in zip(ATTRS,co): coef_rows.append((pname,tname,method,a,float(v)))
            tresult['in_sample_metrics']={m:metrics(y,xx@fit(xx,y,m)[0]+fit(xx,y,m)[1]) for m in ('nnls','ridge','ols')}
            results['by_position'][pname]['targets'][tname]=tresult
    # Paired lateral coefficient contrast is a diagnostic, not a measured footedness effect.
    results['left_right']={'note':'Footedness/left-foot/right-foot data are absent from player_attributes and basic_people; no causal foot-weight estimate is possible. These are positional coefficient contrasts only.'}
    results['left_right']['position_contrasts']={f'{l}_minus_{r}':{m:{a:results['by_position'][l]['targets']['CA'][m]['weights'][a]-results['by_position'][r]['targets']['CA'][m]['weights'][a] for a in ATTRS} for m in ('nnls','ridge','ols')} for l,r in [('DL','DR'),('WBL','WBR'),('ML','MR'),('AML','AMR')]}
    (out/'results.json').write_text(json.dumps(results,indent=2,ensure_ascii=False),encoding='utf-8')
    # Human-readable full matrix: one row per position/target/model/attribute.
    import csv
    with (out/'weights.csv').open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.writer(f); w.writerow(['position','target','model','attribute','weight']); w.writerows(coef_rows)
    (out/'REPORT.md').write_text(f"# M1 CA/PA empirical regression\n\n- Joined rows: {len(uids):,}; valid rows with unique strongest position: {int(valid.sum()):,}.\n- 14 positions × 54 attributes; NNLS, Ridge (alpha=1), OLS; shuffled 5-fold CV.\n- CA and PA are fitted independently. PA is not asserted to be RCA.\n- Footedness fields are not present in the input tables, so an independent left/right-foot effect cannot be identified; CSV positional contrasts are supplied.\n- Important: observational regression coefficients are empirical associations, **not exact game-engine CA/RCA weights**.\n",encoding='utf-8')

def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--db',type=Path,default=DB_DEFAULT); ap.add_argument('--out',type=Path,default=OUT_DEFAULT); ap.add_argument('--selftest',action='store_true'); args=ap.parse_args()
    if args.selftest:
        assert len(POSITIONS)==14 and len(ATTRS)==54 and len(set(ATTRS))==54
        xx=np.random.default_rng(27).normal(size=(80,3)); yy=xx @ np.array([.5,1.,0.])+4
        assert np.allclose(fit(xx,yy,'ols')[0],[.5,1.,0.],atol=1e-8); print('selftest OK'); return 0
    if not args.db.is_file(): print(f'database missing: {args.db}',file=sys.stderr); return 2
    try: run(args.db,args.out)
    except Exception as e: print(f'failed: {e}',file=sys.stderr); return 1
    print(f'Wrote results to {args.out}'); return 0
if __name__=='__main__': raise SystemExit(main())
