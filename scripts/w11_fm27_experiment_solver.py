#!/usr/bin/env python3
"""Solve FM27 controlled experiments without claiming unsupported identifiability.

Inputs are JSON/CSV. Fits are reported as observational linear/log models; they are
not asserted to be game formulas unless rank and residual checks support that claim.
"""
from __future__ import annotations
import argparse, csv, json, math, sqlite3, struct, sys
from pathlib import Path
from typing import Any
import numpy as np
import fm27_config as cfg

OUT = cfg.SCRATCH_DIR / "w11_live_diff_kit" / "d2_experiment_solver_suite" / "out"
ATTRS = [f"attr_{i:02d}" for i in range(54)]

def load_data(path: Path) -> Any:
    if path.suffix.lower() == ".csv":
        with path.open("r", newline="", encoding="utf-8-sig") as f:
            return list(csv.DictReader(f))
    obj=json.loads(path.read_text(encoding="utf-8"))
    return obj.get("samples", obj) if isinstance(obj,dict) else obj

def num(v: Any) -> float:
    if isinstance(v, bool): return float(v)
    return float(v)

def fit(X: np.ndarray, Y: np.ndarray) -> dict:
    if X.ndim != 2 or Y.ndim != 2 or len(X) != len(Y) or not len(X):
        raise ValueError("design/target must be nonempty 2D arrays with equal rows")
    coef, _, rank, singular=np.linalg.lstsq(X,Y,rcond=None)
    pred=X@coef; resid=Y-pred
    return {"coefficients":coef.tolist(),"rank":int(rank),"columns":int(X.shape[1]),
      "rows":int(X.shape[0]),"full_column_rank":bool(rank==X.shape[1]),
      "residual_max_abs":float(np.max(np.abs(resid))),"residual_rmse":float(np.sqrt(np.mean(resid**2))),
      "residuals":resid.tolist(),"singular_values":singular.tolist()}

def numeric_features(samples: list[dict], exclude=()) -> tuple[list[str],np.ndarray]:
    excluded=set(exclude); keys=sorted(set.intersection(*(set(s) for s in samples))-excluded) if samples else []
    keys=[k for k in keys if all(is_numeric(s.get(k)) for s in samples)]
    if not keys: raise ValueError("no shared numeric predictor columns")
    return keys,np.asarray([[num(s[k]) for k in keys] for s in samples],dtype=float)

def is_numeric(v):
    try: num(v); return True
    except (TypeError,ValueError): return False

def rca(data: Any) -> dict:
    samples=data if isinstance(data,list) else data["samples"]
    rows=[]; targets=[]; labels=[]; foot_rows=[]; foot_targets=[]
    for s in samples:
        pos=int(s["position"]); attrs=s.get("attributes",s.get("deltas"))
        if pos<0 or pos>=14: raise ValueError(f"position out of range: {pos}")
        if isinstance(attrs,dict): x=[num(attrs.get(a,attrs.get(str(i),0))) for i,a in enumerate(ATTRS)]
        else: x=list(map(num,attrs))
        if len(x)!=54: raise ValueError("each RCA row requires 54 attribute deltas")
        rows.append(x); targets.append([num(s["rca_delta"])]); labels.append(pos)
        if "foot_delta" in s:
            f=s.get("foot_features",{})
            foot_rows.append([1.0,num(f.get("left",0)),num(f.get("right",0)),num(f.get("weak",0)),num(f.get("strong",0))])
            foot_targets.append([num(s["foot_delta"])])
    result={"method":"per-position ordinary least squares; exactness is assessed by residual and rank",
            "attribute_order":ATTRS,"positions":{},"official_matrix_14x54":None}
    matrix=[]; rank_ok=True
    for p in range(14):
        ix=[i for i,v in enumerate(labels) if v==p]
        if not ix:
            matrix.append(None);rank_ok=False;continue
        X=np.asarray([rows[i] for i in ix]);Y=np.asarray([targets[i] for i in ix])
        r=fit(X,Y); r["attribute_order"]=ATTRS
        result["positions"][str(p)]=r
        matrix.append([row[0] for row in r["coefficients"]] if r["full_column_rank"] else None)
        rank_ok &= r["full_column_rank"]
    result["official_matrix_14x54"]=matrix if rank_ok else None
    result["matrix_status"]="identified" if rank_ok else "underdetermined: each position needs full rank over 54 attributes"
    if foot_rows:
        f=fit(np.asarray(foot_rows),np.asarray(foot_targets)); f["basis"]=["intercept","left","right","weak","strong"]
        result["dual_foot_fit"]=f
        result["dual_foot_status"]="identified" if f["full_column_rank"] else "underdetermined"
    else: result["dual_foot_status"]="held: samples contain no foot_delta/foot_features observations"
    return result

def solve_multi(data: Any, mode: str) -> dict:
    samples=data if isinstance(data,list) else data["samples"]
    if mode=="training":
        outputs=[s.get("attribute_deltas",s.get("outputs")) for s in samples]
        predictors=[s.get("features") for s in samples]
        if not all(isinstance(x,dict) for x in outputs+predictors):
            raise ValueError("training JSON rows need features and attribute_deltas mappings")
    else:
        outputs=[s.get("outputs",{}) for s in samples]
        predictors=[]
        for s in samples:
            predictors.append({k:num(s[k]) for k in ("ca","pa","age","reputation","contract_years") if k in s})
            if "features" in s: predictors[-1].update(s["features"])
        if not all(isinstance(x,dict) for x in outputs): raise ValueError("outputs must be mappings")
    keys=sorted(set.intersection(*(set(x) for x in predictors))) if predictors else []
    keys=[k for k in keys if all(is_numeric(x[k]) for x in predictors)]
    if not keys: raise ValueError("no shared numeric predictors/features")
    # Explicit intercept; avoid silently imputing missing fields.
    X=np.asarray([[1.0]+[num(x[k]) for k in keys] for x in predictors])
    outkeys=sorted(set.intersection(*(set(x) for x in outputs))) if outputs else []
    if not outkeys: raise ValueError("no shared output columns")
    Y=np.asarray([[num(x[k]) for k in outkeys] for x in outputs])
    r=fit(X,Y); r["predictor_basis"]=["intercept"]+keys; r["output_order"]=outkeys
    r["identifiability"]="full rank" if r["full_column_rank"] else "underdetermined; collect independent controlled observations"
    if mode=="training":
        r["interpretation_limits"]="Course, age, personality, coach and facility coefficients are conditional correlations in supplied feature coding. Age-decay curves/personality multipliers require explicit interaction/curve basis columns; none are inferred automatically."
        r["recovery_fatigue_outputs"]=[k for k in outkeys if any(t in k.lower() for t in ("fatigue","fitness","condition"))]
    return r

def solve_valuation(data: Any) -> dict:
    samples=data if isinstance(data,list) else data["samples"]
    predictors=[]; outputs=[]
    for s in samples:
        x={k:num(s[k]) for k in ("ca","pa","age","reputation","contract_years") if k in s}
        x.update({k:num(v) for k,v in s.get("features",{}).items()})
        predictors.append(x); outputs.append(s.get("outputs",{}))
    keys=sorted(set.intersection(*(set(x) for x in predictors))) if predictors else []
    keys=[k for k in keys if all(is_numeric(x[k]) for x in predictors)]
    outkeys=sorted(set.intersection(*(set(x) for x in outputs))) if outputs else []
    if not keys or not outkeys: raise ValueError("valuation rows need shared numeric predictors and outputs mapping (e.g. value, wage)")
    raw=np.asarray([[num(x[k]) for k in keys] for x in predictors],float)
    Y=np.asarray([[num(x[k]) for k in outkeys] for x in outputs],float)
    candidates=[]
    bases=[("linear",raw,keys)]
    if np.all(raw>=0): bases.append(("log1p",np.log1p(raw),[f"log1p({k})" for k in keys]))
    for name,X0,names in bases:
        candidates.append((name,np.column_stack([np.ones(len(raw)),X0]),["intercept"]+names))
        # Continuous one-knot segmented linear candidates; breakpoints are observed-data medians,
        # reported explicitly and never portrayed as discovered engine thresholds.
        if len(raw)>=6:
            for j,k in enumerate(keys):
                for q in (.33,.5,.67):
                    knot=float(np.quantile(X0[:,j],q))
                    hinge=np.maximum(0.0,X0[:,j]-knot)[:,None]
                    candidates.append((f"{name}+hinge",np.column_stack([np.ones(len(raw)),X0,hinge]),["intercept"]+names+[f"max(0,{names[j]}-{knot:.12g})"]))
    scored=[]
    for label,X,basis in candidates:
        r=fit(X,Y); rss=float(np.sum(np.square(r["residuals"])))
        n=max(1,Y.size); p=max(1,int(r["rank"])*Y.shape[1]); bic=n*math.log(max(rss/n,1e-300))+p*math.log(n)
        scored.append((bic,label,basis,r))
    best_rss=min(float(np.sum(np.square(x[3]["residuals"]))) for x in scored)
    scale=max(1.0,float(np.max(np.abs(Y))))
    exact=[x for x in scored if x[3]["residual_max_abs"] <= 1e-12*scale]
    if exact:
        bic,label,basis,r=min(exact,key=lambda z:(z[3]["columns"],z[0]))
        selection_reason="among numerically exact candidates (max residual <= 1e-12*target scale), choose fewest columns; BIC breaks ties"
    else:
        bic,label,basis,r=min(scored,key=lambda z:z[0])
        selection_reason="minimum BIC among candidates"
    r.update({"model_family":label,"predictor_basis":basis,"output_order":outkeys,"bic":bic,
      "candidate_models":len(scored),"candidate_selection":selection_reason+"; candidates are raw linear/log1p and one-knot hinge models with sample-quantile knots",
      "interpretation":"empirical fit only; causal engine formula requires controlled samples, adequate rank, and independent validation"})
    return r

def scan_atlases(result: dict, dbpaths: list[Path]) -> list[dict]:
    # Fingerprints are searched in read-only atlas databases; matching encodings are candidates, not proof of code use.
    nums=[]
    def walk(x):
        if isinstance(x,(int,float)) and math.isfinite(float(x)): nums.append(float(x))
        elif isinstance(x,list):
            for y in x: walk(y)
        elif isinstance(x,dict):
            for k,v in x.items():
                if k in ("coefficients","official_matrix_14x54"): walk(v)
    walk(result); nums=list(dict.fromkeys(nums)); matches=[]
    encodings=[]
    for n in nums:
        for fmt in ("<d","<f"):
            try: encodings.append((n,fmt,struct.pack(fmt,n)))
            except (OverflowError,struct.error): pass
    for db in dbpaths:
        if not db.is_file(): continue
        uri=db.resolve().as_uri()+"?mode=ro"
        try: con=sqlite3.connect(uri,uri=True)
        except sqlite3.Error as e:
            matches.append({"database":str(db),"error":str(e)});continue
        try:
            for (table,) in con.execute("SELECT name FROM sqlite_master WHERE type='table'"):
                safe='"'+table.replace('"','""')+'"'
                for col_info in con.execute(f"PRAGMA table_info({safe})"):
                    col=col_info[1]
                    colq='"'+col.replace('"','""')+'"'
                    try:
                        for rowid,val in con.execute(f"SELECT rowid,{colq} FROM {safe} WHERE typeof({colq})='blob'"):
                            if not isinstance(val,bytes): continue
                            for n,fmt,needle in encodings:
                                at=val.find(needle)
                                if at>=0: matches.append({"database":str(db),"table":table,"column":col,"rowid":rowid,"encoding":fmt,"value":n,"blob_offset":at,"rva":None,"status":"candidate; RVA mapping unknown"})
                    except sqlite3.Error: continue
        finally: con.close()
    return matches

def write_result(name: str, result: dict, out: Path):
    out.mkdir(parents=True,exist_ok=True)
    (out/f"{name}.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    lines=[f"# {name}","",f"- Status: `{result.get('matrix_status',result.get('identifiability','fit completed'))}`",f"- Residual max abs: `{result.get('residual_max_abs','n/a')}`", "", "Rank deficiency or non-zero residual means the requested formula is not established."]
    (out/f"{name}_REPORT.md").write_text("\n".join(lines)+"\n",encoding="utf-8")

def selftest():
    samples=[]
    for p in range(14):
        for i in range(54):
            x=[0.0]*54;x[i]=1
            samples.append({"position":p,"attributes":x,"rca_delta":float(i+1)})
    r=rca(samples)
    assert r["official_matrix_14x54"] and abs(r["official_matrix_14x54"][13][53]-54)<1e-10
    v=solve_multi([{"features":{"x":0},"outputs":{"value":2}},{"features":{"x":1},"outputs":{"value":5}},{"features":{"x":2},"outputs":{"value":8}}],"training")
    assert v["full_column_rank"] and abs(v["coefficients"][1][0]-3)<1e-10

def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--selftest",action="store_true")
    sub=ap.add_subparsers(dest="cmd")
    for name in ("solve-rca","solve-training","solve-valuation"):
        p=sub.add_parser(name);p.add_argument("input",type=Path);p.add_argument("--out",type=Path,default=OUT)
        if name=="solve-rca": p.add_argument("--atlas",type=Path,action="append",default=[])
    a=ap.parse_args(argv)
    try:
        if a.selftest: selftest();print("selftest: OK");return 0
        if not a.cmd: ap.print_help();return 2
        data=load_data(a.input)
        if a.cmd=="solve-rca":
            r=rca(data);paths=a.atlas or [cfg.SCRATCH_DIR/"w8_deep_overnight"/"o4_plugin_v2701_rva_atlas"/"out"/"v2701_plugin_atlas.sqlite",cfg.SCRATCH_DIR/"w9_marathon"/"m8_editor_exe_full_re"/"out"/"editor_atlas.sqlite"]
            r["atlas_matches"]=scan_atlases(r,paths)
            r["atlas_search_status"]="candidate byte-pattern scan; no schema/RVA interpretation assumed"
        else:r=solve_multi(data,"training") if a.cmd=="solve-training" else solve_valuation(data)
        write_result(a.cmd,r,a.out);print(f"wrote {a.out/a.cmd}.json");return 0
    except (ValueError,KeyError,OSError,sqlite3.Error) as e:
        print(f"error: {e}",file=sys.stderr);return 2
    except AssertionError as e:
        print(f"validation failed: {e}",file=sys.stderr);return 1
if __name__=="__main__": raise SystemExit(main())
