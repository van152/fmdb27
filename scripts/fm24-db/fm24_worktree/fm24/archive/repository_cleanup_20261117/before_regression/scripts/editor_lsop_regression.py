#!/usr/bin/env python3
"""Bidirectional good-corpus and malformed-shape regression for editor_preflight."""
from __future__ import annotations
import collections
import copy
import json
import struct
import sys
from pathlib import Path
from typing import Any

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from editor_preflight import (DEFAULT_PROPERTY_MAP, DEFAULT_SCHEMA, _code_to_int, _record,
                              _wire, inspect_decoded, _read_json)
from modding_decode_dbc import PayloadReader

DBC_DIR=ROOT/"reports"/"editor_fmf"/"dbc_decoded"
USER_STEMS=[
    "世界0.25","世界0.25a","世界0.26","世界0.26.1","世界0.26.2",
    "世界0.26.2-test","世界0.3","世界0.3.1","世界0.3.2",
    "中国入欧洲","工农杯","英格兰入欧+无劳工证+12-5",
]
OFFICIAL="Stadium improvements"
CMT_PATH=ROOT/"reports"/"save_decode"/"extracted"/"1 1-大连人"/"1 1-大连人"/"person_db_changes.cmt"
SHAPE_RULES={
    "PREFLIGHT-DB-CHANGE-SHAPE",
    "PREFLIGHT-DB-CHANGE-LSOP-SHAPE",
    "PREFLIGHT-DB-CHANGE-OPCODE-SHAPE",
    "PREFLIGHT-SSDS-ADD-FORBIDDEN",
}


def scalar(node: Any) -> Any:
    return node.get("value") if isinstance(node,dict) else node


def fields(node: Any) -> dict[str,Any]:
    if not isinstance(node,dict): return {}
    return {str(f.get("field_code_reversed_candidate")):f.get("value")
            for f in node.get("fields",[]) if isinstance(f,dict) and f.get("field_code_reversed_candidate")}


def fourcc(node: Any) -> str:
    raw=scalar(node)
    try:
        bs=(int(raw)&0xffffffff).to_bytes(4,"big")
        if all(0x20<=b<=0x7e for b in bs): return bs.decode("ascii")
    except (ValueError,TypeError,OverflowError): pass
    return str(raw)


def cmt_shape_check(path: Path) -> dict[str,Any]:
    data=path.read_bytes()
    if len(data)<12 or data[2:6]!=b"tmc.": raise ValueError("CMT tmc. header missing")
    version,count=struct.unpack_from("<HI",data,6)
    reader=PayloadReader(data);reader.pos=12
    outer_required={"dtty","duni","prty","nwvl","vers","UpAC"}
    missing=collections.Counter(); extra=collections.Counter(); ops=collections.Counter(); entities=collections.Counter()
    dele_value=collections.Counter(); vers_counts=collections.Counter(); bad_rows=[]; nested_lsop=0; invalid_key_rows=0
    for i in range(count):
        node=reader.value(); row=fields(node); absent=outer_required-set(row); surplus=set(row)-outer_required
        if absent: missing.update(absent)
        if surplus: extra.update(surplus)
        if absent or surplus:
            if len(bad_rows)<10: bad_rows.append({"record_index":i,"missing":sorted(absent),"extra":sorted(surplus)})
        table=scalar(row.get("dtty")); dbid=scalar(row.get("duni")); prop=fourcc(row.get("prty"))
        row_version=scalar(row.get("vers")); vers_counts[str(row_version)]+=1
        entities[f"{table}|{'person' if table==1 else 'dtty='+str(table)}"]+=1
        if prop in {"ADDR","COPY","DELE"}: ops[f"{prop}|{table}"]+=1
        nwvl=row.get("nwvl")
        if prop=="DELE": dele_value[f"{nwvl.get('wire_type') if isinstance(nwvl,dict) else type(nwvl).__name__}|{scalar(nwvl)}"]+=1
        if "lsop" in fields(nwvl): nested_lsop+=1
        if (table!=1 or not isinstance(dbid,int) or isinstance(dbid,bool)
                or not isinstance(row_version,int) or isinstance(row_version,bool) or not (0<=row_version<=65535)
                or not isinstance(scalar(row.get("UpAC")),bool)):
            invalid_key_rows+=1
            if len(bad_rows)<10: bad_rows.append({"record_index":i,"error":"invalid dtty/duni/version/UpAC shape", "dtty":table,"duni":dbid,"vers":row_version,"UpAC":scalar(row.get("UpAC"))})
        if prop=="DELE" and not (isinstance(nwvl,dict) and nwvl.get("wire_type")=="0x03" and scalar(nwvl) is True):
            if len(bad_rows)<10: bad_rows.append({"record_index":i,"error":"DELE marker is not boolean true"})
    if reader.pos!=len(data): raise ValueError(f"CMT trailing bytes: {len(data)-reader.pos}")
    violations=sum(missing.values())+sum(extra.values())+nested_lsop+invalid_key_rows+sum(1 for row in bad_rows if row.get("error")=="DELE marker is not boolean true")
    return {"source":str(path.relative_to(ROOT)),"source_kind":"tmc.person_db_changes.cmt","version":version,
            "record_count":count,"fully_consumed":reader.pos==len(data),"record_shape_required":sorted(outer_required),
            "missing_outer_field_occurrences":dict(missing),"unexpected_outer_field_occurrences":dict(extra),
            "row_version_counts":dict(sorted(vers_counts.items())),"opcode_by_dtty":dict(sorted(ops.items())),"entity_counts":dict(sorted(entities.items())),
            "DELE_nwvl_values":dict(sorted(dele_value.items())),"records_with_nested_lsop":nested_lsop,
            "shape_violations":violations,"first_bad_rows":bad_rows}


def make_bad_cases() -> list[tuple[str,dict[str,Any],str]]:
    new_item=_record([_wire("new_value",_record([
        _wire("indx",9,"0x11"),_wire("exis",True,"0x03"),_wire("capc",1200,"0x02")
    ]),"0x0a")])
    fixture={"field_count":6,"fields":[
        _wire("dtty",21,"0x11"),_wire("duni",1001,"0x0f"),
        _wire("prty",_code_to_int("Ssds")),
        _wire("nwvl",_record([_wire("id",_code_to_int("nwvl")),_wire("valu",new_item,"0x0a"),_wire("lsop",1,"0x11")]),"0x0a"),
        _wire("vers",3569,"0x12"),_wire("rdui",1,"0x01")
    ]}
    missing_olvl={"field_count":6,"fields":[
        _wire("dtty",21,"0x11"),_wire("duni",1002,"0x0f"),
        _wire("prty",_code_to_int("Ssds")),
        _wire("nwvl",_record([_wire("id",_code_to_int("capc")),_wire("valu",1500),_wire("lsop",1,"0x11")]),"0x0a"),
        _wire("vers",3569,"0x12"),_wire("rdui",1,"0x01")
    ]}
    dele_missing_key={"field_count":5,"fields":[
        _wire("dtty",1,"0x11"),_wire("prty",_code_to_int("DELE")),
        _wire("nwvl",True,"0x03"),_wire("vers",3569,"0x12"),_wire("rdui",1,"0x01")
    ]}
    return [
        ("fixture_shaped_Ssds_insert_without_snapshot",fixture,"PREFLIGHT-SSDS-ADD-FORBIDDEN"),
        ("lsop1_missing_olvl",missing_olvl,"PREFLIGHT-DB-CHANGE-LSOP-SHAPE"),
        ("DELE_missing_duni",dele_missing_key,"PREFLIGHT-DB-CHANGE-OPCODE-SHAPE"),
    ]


def main() -> int:
    schema=_read_json(DEFAULT_SCHEMA);property_map=_read_json(DEFAULT_PROPERTY_MAP)
    good=[]; total=0; shape_issues=0
    for stem in USER_STEMS+[OFFICIAL]:
        path=DBC_DIR/f"{stem}.json"
        decoded=_read_json(path)
        result=inspect_decoded(decoded,schema,property_map,source=f"dbc:{stem}")
        n=decoded.get("db_changes_table",{}).get("record_count",len(decoded.get("db_changes_table",{}).get("records",[])))
        hits=[i for i in result["violations"] if i["rule_id"] in SHAPE_RULES]
        total+=n;shape_issues+=len(hits)
        good.append({"source":stem,"source_kind":"official" if stem==OFFICIAL else "user",
                     "record_count":n,"shape_violation_count":len(hits),
                     "shape_violations_by_rule":dict(collections.Counter(i["rule_id"] for i in hits)),
                     "all_preflight_issue_count":len(result["violations"]),
                     "status":"PASS" if not hits else "FAIL"})
        print(f"[{stem}] {n} records: shape issues {len(hits)}",flush=True)
    cmt=cmt_shape_check(CMT_PATH)
    negatives=[]
    for name,row,expected in make_bad_cases():
        result=inspect_decoded({"db_changes_table":{"records":[row]}},schema,property_map,source=f"negative:{name}")
        caught=sorted({item["rule_id"] for item in result["violations"]})
        # Each injected malformed shape must trigger its expected shape rule.
        caught_shape=sorted(set(caught)&SHAPE_RULES)
        negatives.append({"case":name,"expected_rule":expected,"caught_rules":caught,
                          "caught_shape_rules":caught_shape,"issue_count":len(result["violations"]),
                          "pass":expected in caught_shape})
        print(f"[negative:{name}] expected {expected}: {'PASS' if expected in caught_shape else 'FAIL'}",flush=True)
    status=(shape_issues==0 and cmt["shape_violations"]==0 and all(x["status"]=="PASS" for x in good)
            and all(x["pass"] for x in negatives))
    report={"tool":"editor_lsop_regression.py","preflight_version":2,
            "inputs":{"user_profile_count":len(USER_STEMS),"official_dbc":"Stadium improvements",
                      "cmt":str(CMT_PATH.relative_to(ROOT))},
            "good_corpus":{"dbc_sources":good,"dbc_record_count":total,"dbc_shape_violations":shape_issues,
                           "cmt":cmt,"all_sources_shape_violations":shape_issues+cmt["shape_violations"],
                           "false_positive_count":shape_issues+cmt["shape_violations"]},
            "negative_cases":{"total":len(negatives),"passed":sum(bool(x["pass"]) for x in negatives),"cases":negatives},
            "status":"PASS" if status else "FAIL"}
    out=ROOT/"reports"/"editor_gen"/"LSOP_PREFLIGHT_REGRESSION.json"
    out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("wrote",out,"status",report["status"],flush=True)
    return 0 if status else 1

if __name__=="__main__": raise SystemExit(main())
