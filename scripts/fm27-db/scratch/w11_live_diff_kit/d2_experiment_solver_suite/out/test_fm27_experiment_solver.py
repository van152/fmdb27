#!/usr/bin/env python3
"""Synthetic-truth end-to-end tests for the D2 FM27 experiment solver.

No game/editor process is launched and no external atlas is modified. Temporary O4/M8
SQLite fixtures verify the read-only fingerprint API against known constant bytes.
"""
from __future__ import annotations
import json, math, sqlite3, struct, sys, tempfile
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parents[4]
sys.path.insert(0,str(ROOT/"scripts"))
import w11_fm27_experiment_solver as solver
import w11_fm27_experiment_bridge as bridge

TOL=1e-6

def assert_close(actual,expected,label):
    err=float(np.max(np.abs(np.asarray(actual,dtype=float)-np.asarray(expected,dtype=float))))
    assert err<TOL,f"{label}: max error {err} >= {TOL}"
    return err

def rca_truth_test():
    rng=np.random.default_rng(2701)
    truth=rng.uniform(-3,3,size=(14,54))
    samples=[]
    for pos in range(14):
        for attr in range(54):
            x=np.zeros(54);x[attr]=1
            samples.append({"position":pos,"attributes":x.tolist(),"rca_delta":float(truth[pos,attr])})
    # Five independent foot-control samples identify the explicit foot basis.
    foot_truth=np.array([.25,1.1,-.7,.4,-.2])
    for f in ([0,0,0,0],[1,0,0,0],[0,1,0,0],[0,0,1,0],[0,0,0,1]):
        feats={k:float(v) for k,v in zip(("left","right","weak","strong"),f)}
        pred=float(foot_truth @ np.array([1,*f]))
        samples.append({"position":0,"attributes":[0.0]*54,"rca_delta":0.0,"foot_delta":pred,"foot_features":feats})
    result=solver.rca(samples)
    assert result["matrix_status"]=="identified",result["matrix_status"]
    err=assert_close(result["official_matrix_14x54"],truth,"14x54 RCA matrix")
    foot=result["dual_foot_fit"]
    assert foot["full_column_rank"]
    assert_close([row[0] for row in foot["coefficients"]],foot_truth,"dual-foot coefficients")
    return {"max_abs_error":err,"shape":[14,54],"foot_coefficients":foot_truth.tolist()}

def training_truth_test():
    rng=np.random.default_rng(2702)
    names=["course::technical","course::aerobic","age","personality_professionalism","personality_ambition","coach_stars","facility_level"]
    n=90
    features=rng.uniform(-1,1,size=(n,len(names)))
    # Binary course indicators / sensible scale for controlled covariates.
    features[:,0]=(features[:,0]>0).astype(float);features[:,1]=(features[:,1]>0).astype(float)
    features[:,2]=18+features[:,2]*12
    features[:,3:5]=10+features[:,3:5]*5
    features[:,5:]=3+features[:,5:]*2
    design=np.column_stack([np.ones(n),features])
    truth=rng.normal(0,.05,size=(len(names)+1,56))
    target=design@truth
    keys=[f"PD{i+1:02d}" for i in range(54)]+["fatigue_delta","fitness_delta"]
    samples=[]
    for i in range(n):
        samples.append({"features":{k:float(v) for k,v in zip(names,features[i])},
                        "attribute_deltas":{k:float(v) for k,v in zip(keys,target[i])}})
    result=solver.solve_multi(samples,"training")
    assert result["full_column_rank"],"training design unexpectedly rank deficient"
    assert result["output_order"]==sorted(keys)
    recovered=np.asarray(result["coefficients"])
    output_truth=truth[:,[keys.index(k) for k in result["output_order"]]]
    row_order=[0]+[1+names.index(k) for k in sorted(names)]
    truth_reordered=output_truth[row_order,:]
    err=assert_close(recovered,truth_reordered,"training course/personality/age growth equation")
    return {"max_abs_error":err,"rows":n,"predictors":names,"outputs":len(keys)}

def valuation_truth_test():
    ca=np.linspace(1,200,60)
    truth=125000.0+34500.0*np.log1p(ca)
    samples=[{"ca":float(x),"outputs":{"value":float(y)}} for x,y in zip(ca,truth)]
    result=solver.solve_valuation(samples)
    prediction=np.asarray(result["residuals"],dtype=float)
    err=float(np.max(np.abs(prediction)))
    assert err<TOL,f"valuation prediction residual {err} >= {TOL}"
    assert "log1p" in result["model_family"],f"expected log model, selected {result['model_family']}"
    return {"max_abs_residual":err,"selected_model":result["model_family"],"rows":len(samples)}

def atlas_truth_test(rca_result):
    # Put exact known weight constants in separate temporary O4/M8-style read-only databases.
    needle=b"".join(struct.pack("<d",float(v)) for v in rca_result["official_matrix_14x54"][0][:8])
    with tempfile.TemporaryDirectory(prefix="fm27_d2_atlas_") as td:
        paths=[]
        for name in ("O4_plugin_atlas.sqlite","M8_editor_atlas.sqlite"):
            path=Path(td)/name;con=sqlite3.connect(path)
            con.execute("CREATE TABLE const_blobs(name TEXT, data BLOB)")
            con.execute("INSERT INTO const_blobs VALUES(?,?)",("synthetic_rca_constants",needle));con.commit();con.close();paths.append(path)
        found=solver.scan_atlases({"coefficients":[] ,"official_matrix_14x54":[rca_result["official_matrix_14x54"]]},paths)
        assert len(found)>=2,"constant fingerprint not found in both atlas fixtures"
        assert {Path(x["database"]).name for x in found}=={p.name for p in paths}
        assert all(x["status"].startswith("candidate") and x["rva"] is None for x in found)
        return {"fixture_databases":[p.name for p in paths],"candidate_matches":len(found),"read_only":True}

def bridge_test():
    row={"experiment_type":"rca","uid":42,"position":3,"rca_delta":2.0,"attributes":[0.0]*54}
    normalized=bridge.convert(row,"rca")
    assert normalized["uid"]==42 and len(normalized["attributes"])==54
    return {"schema_conversion":"passed"}

def main():
    solver.selftest()
    rca=rca_truth_test()
    training=training_truth_test()
    valuation=valuation_truth_test()
    atlas_samples=[]
    for p in range(14):
        for j in range(54):
            x=[float(i==j) for i in range(54)]
            atlas_samples.append({"position":p,"attributes":x,"rca_delta":float((j+1)*(p+1))})
    atlas=atlas_truth_test(solver.rca(atlas_samples))
    bridge=bridge_test()
    result={"status":"PASS","tolerance":TOL,"tests":{"rca":rca,"training":training,"valuation":valuation,"atlas_search":atlas,"bridge":bridge},"claims":"Synthetic fixture validation only; no FM27 runtime formula or real atlas RVA is established."}
    out=Path(__file__).resolve().parent
    (out/"synthetic_selftest_results.json").write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding="utf-8")
    print(json.dumps(result,indent=2,ensure_ascii=False))
    return 0

if __name__=="__main__":
    try:raise SystemExit(main())
    except (AssertionError,ValueError,KeyError) as e:
        print(f"FAIL: {e}",file=sys.stderr);raise SystemExit(1)
