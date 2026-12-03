#!/usr/bin/env python3
"""Round 2: cross-validated residual attribution and nonlinear model comparison."""
from __future__ import annotations
import argparse,csv,json,sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent)); import fm27_config as cfg
from w9_m1_ca_rca_exact_solver import POSITIONS,ATTRS,metrics,fit,load
DB=cfg.SCRATCH_DIR/'w8_deep_overnight'/'o1_full_sqlite_warehouse'/'out'/'fm27_warehouse.sqlite'
OUT=cfg.SCRATCH_DIR/'w9_marathon'/'m1_ca_rca_exact_solver'/'out'

def read_extended(db):
 import sqlite3
 con=sqlite3.connect(f'file:{Path(db).as_posix()}?mode=ro',uri=True)
 rows=con.execute('select p.uid,b.DOB_year,b.CA,b.PA from player_attributes p join basic_people b on b.uid=p.uid').fetchall(); con.close()
 a=np.asarray(rows,dtype=float); return a[:,0].astype(np.int64),a[:,1],a[:,2:]
def run(db,out):
 uids,pos,x,yp,valid,main=load(db); duid,dob,ca_pa=read_extended(db)
 # Same UID-order join contract; map DOB robustly without depending on SQL row order.
 if not np.array_equal(uids,duid):
  dobmap=dict(zip(duid.tolist(),dob.tolist())); dob=np.array([dobmap[u] for u in uids])
 age=2026-dob
 valid &= np.isfinite(age)&(age>=0)&(age<=100)
 ids=np.flatnonzero(valid); X=x[valid].astype(np.float32); P=pos[valid].astype(np.float32); y=yp[valid,0].astype(np.float32); ag=age[valid].astype(np.float32); m=main[valid]
 rng=np.random.default_rng(27002); perm=rng.permutation(len(y)); folds=np.array_split(perm,5)
 basepred=np.empty(len(y),np.float32)
 # Replicate round-one strongest-position ridge (alpha=1), genuinely out-of-fold.
 for f in folds:
  tr=np.setdiff1d(perm,f,assume_unique=False)
  for pi in range(len(POSITIONS)):
   trp=tr[m[tr]==pi]; tep=f[m[f]==pi]
   if len(tep):
    if len(trp)<60: basepred[tep]=np.mean(y[trp]) if len(trp) else np.mean(y[tr])
    else:
     c,b=fit(X[trp].astype(float),y[trp].astype(float),'ridge'); basepred[tep]=X[tep]@c+b
 # Extended features: all 14 position ratings, top-2 margin, nonlinear age basis, all attributes.
 sortedp=np.sort(P,axis=1); margin=(sortedp[:,-1]-sortedp[:,-2])[:,None]
 agebasis=np.column_stack([ag,ag**2/100, np.maximum(ag-18,0),np.maximum(ag-25,0),np.maximum(ag-30,0),np.maximum(ag-35,0)]).astype(np.float32)
 # Include main-position indicator to allow GK/outfield and positional CA regimes.
 onehot=np.eye(len(POSITIONS),dtype=np.float32)[m]
 F=np.column_stack([X,P/20,margin/20,agebasis,onehot]).astype(np.float32)
 from sklearn.ensemble import HistGradientBoostingRegressor, ExtraTreesRegressor
 models={'hist_gradient_boosting':HistGradientBoostingRegressor(max_iter=180,max_leaf_nodes=31,learning_rate=.08,l2_regularization=2.0,early_stopping=True,validation_fraction=.1,n_iter_no_change=12,random_state=27)}
 preds={name:np.empty(len(y),np.float32) for name in models}
 for f in folds:
  tr=np.setdiff1d(perm,f,assume_unique=False)
  for name,prototype in models.items():
   model=prototype.__class__(**prototype.get_params()); model.fit(F[tr],y[tr]); preds[name][f]=model.predict(F[f])
 report={'sample_n':len(y),'cv_folds':5,'baseline':'round-one position-specific Ridge alpha=1, independently refit in each train fold','features':['54 attributes','14 position proficiencies','top-two position gap','age and hinge/squared age transforms','main-position indicators'],'cv':{'position_ridge':metrics(y,basepred)},'diagnostics':{},'limitations':['Database source has no footedness/left-foot/right-foot data; foot strength attribution cannot be tested.','No hidden CA weighting fields are present in player_attributes/basic_people. Correlations cannot establish hidden attributes participate in engine CA.','DOB_year-derived age uses 2026 as reference year; exact in-game reference date is unavailable.','All reported effects are predictive associations, not game-engine causal weights.']}
 for name,pred in preds.items(): report['cv'][name]=metrics(y,pred)
 bestname=min(report['cv'],key=lambda k:report['cv'][k]['mae']); bestpred=basepred if bestname=='position_ridge' else preds[bestname]
 residual=y-bestpred; order=np.argsort(np.abs(residual))[::-1]; top=order[:min(5000,len(order))]
 groups={}
 for label,mask in [('GK',m==POSITIONS.index('GK')),('outfield',m!=POSITIONS.index('GK')),('CA_le_100',y<=100),('CA_gt_100',y>100),('age_lt_18',ag<18),('age_18_23',(ag>=18)&(ag<=23)),('age_24_29',(ag>=24)&(ag<=29)),('age_ge_30',ag>=30),('single_dominant',margin[:,0]>=8),('close_multiple_positions',margin[:,0]<3)]:
  groups[label]={'n':int(mask.sum()),'mae':float(np.mean(np.abs(residual[mask]))) if mask.any() else None,'bias':float(np.mean(residual[mask])) if mask.any() else None}
 report['diagnostics']={'best_cv_model':bestname,'top5000_abs_error_mean':float(np.mean(np.abs(residual[top]))),'top5000_abs_error_p95':float(np.quantile(np.abs(residual[top]),.95)),'top5000_mean_signed_residual':float(np.mean(residual[top])),'by_group':groups,'top_residual_uids':[int(uids[ids[i]]) for i in top[:100]]}
 out.mkdir(parents=True,exist_ok=True); (out/'round2_results.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
 with (out/'top5000_residuals.csv').open('w',newline='',encoding='utf-8-sig') as h:
  w=csv.writer(h); w.writerow(['uid','main_position','age_approx','CA','PA','prediction','signed_residual','abs_residual','top_position_score','second_position_score','position_gap'])
  for i in top:
   sp=np.sort(P[i]); w.writerow([int(uids[ids[i]]),POSITIONS[m[i]],float(ag[i]),float(y[i]),float(yp[valid][i,1]),float(bestpred[i]),float(residual[i]),float(abs(residual[i])),float(sp[-1]),float(sp[-2]),float(sp[-1]-sp[-2])])
 (out/'ROUND2_REPORT.md').write_text('# 第2轮：残差归因与非线性验证\n\n'+f"有效样本：{len(y):,}；采用 5 折 OOF 预测。\n\n## 全样本交叉验证\n\n"+'|模型|MAE|RMSE|P95绝对误差|R²|\n|---|---:|---:|---:|---:|\n'+''.join(f"|{k}|{v['mae']:.4f}|{v['rmse']:.4f}|{v['p95_abs_error']:.4f}|{v['r2']:.5f}|\n" for k,v in report['cv'].items())+'\n## 归因限制\n\n'+'\n'.join('- '+x for x in report['limitations'])+'\n\nTop 5,000 误差样本及分组诊断见 `top5000_residuals.csv` 与 `round2_results.json`。非线性模型使用属性、全部位置熟练度、第一/第二位置差、年龄变换和主位置类别；该结果衡量预测增益，不证明机制因果。\n',encoding='utf-8')
def main():
 ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--db',type=Path,default=DB); ap.add_argument('--out',type=Path,default=OUT); ap.add_argument('--selftest',action='store_true'); a=ap.parse_args()
 if a.selftest: assert len(POSITIONS)==14 and len(ATTRS)==54; print('selftest OK'); return 0
 if not a.db.is_file(): print(f'missing DB: {a.db}',file=sys.stderr); return 2
 try: run(a.db,a.out)
 except Exception as e: print(f'failed: {e}',file=sys.stderr); return 1
 print(f'Wrote round 2 report to {a.out}'); return 0
if __name__=='__main__': raise SystemExit(main())
