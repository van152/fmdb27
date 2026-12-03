#!/usr/bin/env python3
"""Convert D1 multi-diff exports into D2 solver rows and optionally solve immediately."""
from __future__ import annotations
import argparse, csv, json, sys
from pathlib import Path
import fm27_config as cfg
import w11_fm27_experiment_solver as solver

DEFAULT_OUT=cfg.SCRATCH_DIR/"w11_live_diff_kit"/"d2_experiment_solver_suite"/"out"
KINDS=("rca","training","valuation")
ALIASES={"rca":{"rca_delta":("rca_delta","delta_rca","rca"),"position":("position","pos","position_index")},
 "training":{"attribute_deltas":("attribute_deltas","deltas","outputs"),"course":("course","training_course"),"age":("age","age_years"),"coach":("coach","coach_stars")},
 "valuation":{"outputs":("outputs","valuation","after"),"ca":("ca","current_ability"),"pa":("pa","potential_ability"),"age":("age","age_years"),"reputation":("reputation","rep"),"contract_years":("contract_years","contract_length")}}

def read_input(path):
    if path.suffix.lower()==".csv":
        with path.open(newline="",encoding="utf-8-sig") as f:return list(csv.DictReader(f))
    obj=json.loads(path.read_text(encoding="utf-8"))
    if isinstance(obj,list):return obj
    for key in ("samples","multi_diff","records","experiments"):
        if isinstance(obj.get(key),list):return obj[key]
    raise ValueError("input JSON must be an array or contain samples/multi_diff/records/experiments array")

def delta_of(change):
    for k in ("delta","difference","change","delta_value"):
        if k in change:return float(change[k])
    if "before" in change and "after" in change:return float(change["after"])-float(change["before"])
    if "old" in change and "new" in change:return float(change["new"])-float(change["old"])
    raise ValueError(f"change has no numeric delta or before/after pair: {change}")

def flatten_changes(row):
    """Convert semantic D1 change entries to {field: delta}; never infer unknown offsets."""
    base={}
    changes=row.get("changes",row.get("diffs",[]))
    if isinstance(changes,dict):
        for k,v in changes.items():base[k]=float(v.get("delta",v.get("after",0))-v.get("before",0)) if isinstance(v,dict) else float(v)
    elif isinstance(changes,list):
        for c in changes:
            field=c.get("field",c.get("name",c.get("semantic_field")))
            if not field:continue
            value=delta_of(c)
            if field in base and base[field]!=value:raise ValueError(f"conflicting changes for semantic field {field}")
            base[field]=value
    return base

def pick(row,names,default=None):
    for n in names:
        if n in row:return row[n]
    return default

def numeric_map(value):
    if isinstance(value,str):
        try:value=json.loads(value)
        except json.JSONDecodeError:return None
    if isinstance(value,dict):return {str(k):float(v) for k,v in value.items()}
    if isinstance(value,list):return [float(v) for v in value]
    return None

def convert(row,kind):
    # CSV empty cells are absent observations, not numeric zeroes.
    row={k:v for k,v in row.items() if v not in ("", None, "-")}
    # A D1 multi-diff may already carry solver-ready rows or semantic field-labelled changes.
    changes=flatten_changes(row)
    explicit=dict(row)
    meta=row.get("metadata",{}) if isinstance(row.get("metadata",{}),dict) else {}
    for k,v in meta.items():explicit.setdefault(k,v)
    uid=pick(explicit,("uid","player_uid","id"))
    if kind=="rca":
        pos=pick(explicit,ALIASES[kind]["position"])
        attrs=pick(explicit,("attributes","attribute_deltas","attribute_changes","deltas"))
        if attrs is None:
            attrs={k:v for k,v in changes.items() if k.startswith("PD") or k.startswith("attr_")}
        attrs=numeric_map(attrs) if isinstance(attrs,str) else attrs
        target=pick(explicit,ALIASES[kind]["rca_delta"])
        if target is None:target=changes.get("rca",changes.get("RCA",changes.get("rca_value")))
        if target is None:raise ValueError(f"uid={uid}: RCA target missing; D1 must label RCA semantic delta")
        if pos is None:raise ValueError(f"uid={uid}: position missing")
        if attrs is None:raise ValueError(f"uid={uid}: 54 attribute deltas missing")
        # Normalize common PDxx field names to solver's canonical ordered labels.
        if isinstance(attrs,dict):
            normalized={}
            for i in range(54):
                for k in (f"attr_{i:02d}",f"PD{i:02d}",f"PD{i+1:02d}",str(i)):
                    if k in attrs:normalized[f"attr_{i:02d}"]=float(attrs[k]);break
            attrs=normalized
        result={"uid":uid,"position":int(pos),"attributes":attrs,"rca_delta":float(target)}
        foot=pick(explicit,("foot_delta","dual_foot_delta"))
        if foot is not None:result["foot_delta"]=float(foot);result["foot_features"]=explicit.get("foot_features",{})
        return result
    if kind=="training":
        attrs=pick(explicit,ALIASES[kind]["attribute_deltas"])
        if attrs is None:attrs={k:v for k,v in changes.items() if k.startswith("PD") or k.startswith("attr_") or k.lower() in ("fatigue","fitness","condition")}
        attrs=numeric_map(attrs) if isinstance(attrs,str) else attrs
        if not isinstance(attrs,dict):raise ValueError(f"uid={uid}: training attribute_deltas must be a mapping")
        features=pick(explicit,("features",),{})
        if isinstance(features,str):features=json.loads(features)
        features=dict(features or {})
        reserved={"uid","sample_id","course","training_course","age","age_years","coach","coach_stars","facility","facility_level","personality"}
        for k in reserved:
            if k in explicit and k not in ("uid","sample_id"):features.setdefault(k,explicit[k])
        pers=explicit.get("personality",{})
        if isinstance(pers,str):pers=json.loads(pers)
        if isinstance(pers,dict):features.update({f"personality_{k}":v for k,v in pers.items()})
        # Categorical course becomes an explicit one-hot feature; IDs are stable in dataset.
        course=pick(explicit,ALIASES[kind]["course"])
        if course is not None:
            features[f"course::{course}"]=1.0
        for k in ("age","coach","coach_stars","facility","facility_level"):
            if k in features and isinstance(features[k],str):features[k]=float(features[k])
        return {"uid":uid,"features":features,"attribute_deltas":{str(k):float(v) for k,v in attrs.items()}}
    outputs=pick(explicit,("outputs",))
    if outputs is None:
        # Allow explicit post-measurement amount with baseline_* columns; deltas are preferred.
        val=pick(explicit,("value_delta","valuation_delta","market_value_delta"))
        wage=pick(explicit,("wage_delta","salary_delta"))
        outputs={}
        if val is not None:outputs["value_delta"]=float(val)
        if wage is not None:outputs["wage_delta"]=float(wage)
    if isinstance(outputs,str):outputs=json.loads(outputs)
    if not isinstance(outputs,dict) or not outputs:raise ValueError(f"uid={uid}: valuation outputs mapping missing")
    result={"uid":uid,"outputs":{str(k):float(v) for k,v in outputs.items()}}
    for k in ("ca","pa","age","reputation","contract_years"):
        v=pick(explicit,ALIASES[kind].get(k,(k,)))
        if v is not None:result[k]=float(v)
    feat=explicit.get("features")
    if isinstance(feat,str):feat=json.loads(feat)
    if isinstance(feat,dict):result["features"]={k:float(v) for k,v in feat.items()}
    return result

def write_csv(path,rows,kind):
    # CSV represents nested maps as JSON cells so the exact JSON structure remains lossless.
    fields=sorted(set(k for r in rows for k in r))
    with path.open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        for row in rows:w.writerow({k:json.dumps(v,ensure_ascii=False) if isinstance(v,(dict,list)) else v for k,v in row.items()})

def run(kind,input_path,out):
    rows=read_input(input_path)
    typed=[r for r in rows if r.get("experiment_type") in KINDS]
    if typed: rows=[r for r in typed if r.get("experiment_type")==kind]
    converted=[convert(row,kind) for row in rows]
    if not converted:raise ValueError(f"no {kind} samples in D1 input")
    out.mkdir(parents=True,exist_ok=True)
    (out/f"{kind}_solver_input.json").write_text(json.dumps({"schema":"fm27-d2-{kind}-v1".format(kind=kind),"source":str(input_path),"samples":converted},ensure_ascii=False,indent=2),encoding="utf-8")
    write_csv(out/f"{kind}_solver_input.csv",converted,kind)
    if kind=="rca":
        result=solver.rca(converted)
        paths=[cfg.SCRATCH_DIR/"w8_deep_overnight"/"o4_plugin_v2701_rva_atlas"/"out"/"v2701_plugin_atlas.sqlite",cfg.SCRATCH_DIR/"w9_marathon"/"m8_editor_exe_full_re"/"out"/"editor_atlas.sqlite"]
        result["atlas_matches"]=solver.scan_atlases(result,paths)
        result["atlas_search_status"]="O4/M8 exact float byte-pattern candidate search; RVA is not asserted without atlas mapping"
    elif kind=="training":result=solver.solve_multi(converted,"training")
    else:result=solver.solve_valuation(converted)
    solver.write_result(f"{kind}_from_d1",result,out)
    return result

def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--selftest",action="store_true")
    sub=ap.add_subparsers(dest="command")
    p=sub.add_parser("run",help="convert D1 JSON/CSV and immediately solve")
    p.add_argument("--kind",choices=(*KINDS,"all"),required=True);p.add_argument("input",type=Path);p.add_argument("--out",type=Path,default=DEFAULT_OUT)
    a=ap.parse_args(argv)
    try:
        if a.selftest:
            assert convert({"uid":7,"position":2,"rca_delta":1,"attributes":[0]*54},"rca")["position"]==2
            assert convert({"uid":7,"features":{"age":20},"attribute_deltas":{"PD01":0.2}},"training")["attribute_deltas"]["PD01"]==0.2
            print("selftest: OK");return 0
        if a.command!="run":ap.print_help();return 2
        kinds=KINDS if a.kind=="all" else (a.kind,)
        failures=[]
        for kind in kinds:
            try:
                r=run(kind,a.input,a.out);print(f"{kind}: wrote results; max residual={r.get('residual_max_abs','per-position; see JSON')}")
            except ValueError as e:
                if a.kind=="all":failures.append(f"{kind}: {e}");continue
                raise
        if failures:
            (a.out/"bridge_skipped.json").write_text(json.dumps({"skipped":failures},indent=2),encoding="utf-8")
            print("Skipped kinds without valid rows: "+"; ".join(failures),file=sys.stderr)
        return 0
    except (ValueError,KeyError,OSError,TypeError) as e:print(f"error: {e}",file=sys.stderr);return 2
if __name__=="__main__":raise SystemExit(main())
