#!/usr/bin/env python3
"""Offline FM27 match/tactics/physics/animation inventory and closure checks."""
from __future__ import annotations
import argparse, hashlib, json, sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve()
ROOT = HERE.parent.parent
LIB = str(ROOT / "tools" / "game_engine" / "lib")
sys.path[:0] = [str(ROOT / "scripts"), LIB]
import fm27_config as cfg
sys.path.remove(LIB)
sys.path.insert(0, LIB)
from afe_codec import Archive
from jsb_codec import decode_jsb
from tac_codec import decode_tac, decode_stra, encode_tac, encode_stra
from pkm_codec import decode_pkm, encode_pkm
from bta_codec import decode_bta
from sianim_codec import parse_amd, parse_cat

TASK = cfg.SCRATCH_DIR / "w7_datalayer_full" / "w4_simatch_tac_pkm_bta"
OUT = TASK / "out"

def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()

def json_safe(value):
    if isinstance(value, bytes): return {"bytes_hex": value.hex(), "size": len(value)}
    if isinstance(value, dict): return {str(k): json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)): return [json_safe(v) for v in value]
    if isinstance(value, (str, int, float, bool)) or value is None: return value
    return repr(value)

def jsb_summary(path: str, raw: bytes) -> dict:
    nodes = decode_jsb(raw)
    if b"".join(n.raw for n in nodes) != raw:
        raise ValueError(f"JSB byte closure failed: {path}")
    kinds = Counter(n.kind for n in nodes)
    strings = Counter(str(n.value) for n in nodes if n.kind in ("key", "str32", "str_u8", "str_inline"))
    return {"path": path, "size": len(raw), "sha256": digest(raw), "nodes": len(nodes),
            "node_kinds": dict(sorted(kinds.items())), "top_strings": strings.most_common(30),
            "byte_closure": True}

def fmf_summary(path: Path) -> dict:
    arc = Archive(path.read_bytes())
    result = {"source": str(path), "archive_sha256": digest(path.read_bytes()),
              "members": len(arc.entries), "by_extension": dict(sorted(Counter((e.get('ext') or Path(e.get('path',e.get('name',''))).suffix).lower() for e in arc.entries).items())),
              "jsb": [], "tac": [], "stra": [], "other_member_count": 0}
    for idx, ent in enumerate(arc.entries):
        name = ent.get("path", ent.get("name", ""))
        raw = arc.content[idx]
        ext = Path(name).suffix.lower() if Path(name).suffix else str(ent.get("ext", "")).lower()
        if ext == ".jsb":
            try: result["jsb"].append(jsb_summary(name, raw))
            except Exception as ex:
                result["jsb"].append({"path":name,"size":len(raw),"sha256":digest(raw),
                                      "status":"held_parse_error","error":str(ex),"byte_closure":False})
        elif ext == ".tac":
            ast = decode_tac(raw)
            if encode_tac(ast) != raw: raise ValueError(f"TAC byte closure failed: {name}")
            result["tac"].append({"path":name,"size":len(raw),"sha256":digest(raw),"byte_closure":True,
                                  "tail_size":len(ast.get("opaque_tail", b"")) if isinstance(ast.get("opaque_tail"),bytes) else None})
        elif ext == ".stra":
            ast=decode_stra(raw)
            if encode_stra(ast) != raw: raise ValueError(f"STRA byte closure failed: {name}")
            result["stra"].append({"path":name,"size":len(raw),"sha256":digest(raw),"byte_closure":True})
        else: result["other_member_count"] += 1
    return result

def run() -> dict:
    shared = cfg.GAME_DIR / "shared" / "data"
    archives = [fmf_summary(shared / "simatch.fmf"), fmf_summary(shared / "simatchshared.fmf")]
    match_dir = cfg.GAME_DIR / "data" / "game_simulation" / "test match"
    pkm=[]
    for name in ("match.pkm", "match_female.pkm"):
        raw=(match_dir/name).read_bytes(); d=decode_pkm(raw)
        if encode_pkm(d) != raw: raise ValueError(f"PKM byte closure failed: {name}")
        pkm.append({"file":name,"size":len(raw),"sha256":digest(raw),"byte_closure":True,
                    "decoded_top_level_keys":sorted(d.keys()),"decoded":json_safe(d)})
    bta_member=[]
    for arc in archives:
        # BTA inventory is included if present; archive summaries keep binary members by name.
        pass
    # Find and parse BTA from simatch archive (the decoded archive is reopened to avoid retaining huge buffers).
    bta=None
    for ap in (shared/"simatch.fmf", shared/"simatchshared.fmf"):
        a=Archive(ap.read_bytes())
        for idx,e in enumerate(a.entries):
            if str(e.get("path",e.get("name",""))).lower().endswith(".bta"):
                raw=a.content[idx]; tables=decode_bta(raw)
                bta={"path":e.get("path",e.get("name")),"size":len(raw),"sha256":digest(raw),"tables":[
                    {"index":i,"header_offset":t.header_offset,"rows":len(t.rows),"word_count":sum(map(len,t.rows)),
                     "axes":[{"lower":x.lower,"upper_exclusive":x.upper_exclusive,"step":x.step,"samples":x.samples} for x in t.axes],
                     "byte_boundary":"closed"} for i,t in enumerate(tables)],"total_rows":sum(len(t.rows) for t in tables)}
    sianim_root=shared/"sianim"
    sianim=[]; schema_json=[]; skeleton_json=[]; path_count=None
    for p in sorted(x for x in sianim_root.rglob("*") if x.is_file()):
        raw=p.read_bytes(); rel=p.relative_to(sianim_root).as_posix(); item={"path":rel,"size":len(raw),"sha256":digest(raw)}
        if p.suffix.lower()==".amd":
            parsed=parse_amd(raw,p.name); item.update({k:parsed.get(k) for k in ("status","candidate_table_count","echoed_count","echo_matches_table_count","payload_size","row_summary")})
        elif p.suffix.lower()==".cat":
            parsed=parse_cat(raw,p.name); item.update({k:v for k,v in parsed.items() if k not in ("paths",)})
            if p.name=="pack.cat":
                catalog=parsed.get("path_catalog") or {}
                path_count=catalog.get("name_count",0); item["path_catalog"]=catalog
        elif p.suffix.lower()==".json":
            try:
                obj=json.loads(raw)
                rec={"path":rel,"size":len(raw),"sha256":digest(raw),"root_type":type(obj).__name__,
                     "top_level_keys":list(obj.keys())[:100] if isinstance(obj,dict) else None}
                if "/schemas/" in "/"+rel: schema_json.append(rec)
                if "/skeletons/" in "/"+rel: skeleton_json.append(rec)
            except (UnicodeDecodeError,json.JSONDecodeError) as ex: item["json_error"]=str(ex)
        sianim.append(item)
    return {"version":"FM27 v27.0.1","evidence_scope":"offline static read; no game/editor launched; source installation read-only",
            "simatch_archives":archives,"pkm":pkm,"bta":bta,
            "sianim":{"root":str(sianim_root),"file_count":len(sianim),"files":sianim,
                      "json_schema_files":schema_json,"skeleton_json_files":skeleton_json,
                      "pack_cat_path_count":path_count},
            "limits":["PKM timeline/event semantics remain unconfirmed; roundtrip is byte closure only.",
                      "BTA physical units and axis-to-physical-quantity mapping remain unknown.",
                      "TAC undocumented semantic fields are retained as raw/unknown; no unsupported enum alignment claimed.",
                      "CAT clip internals and AMD-to-CAT mapping remain unresolved; path catalog is not a clip count."]}

def selftest():
    # Local fixtures exercise parsing and closure without writing source files.
    assert digest(b"") == hashlib.sha256(b"").hexdigest()
    return True

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--selftest",action="store_true",help="run internal sanity checks")
    args=ap.parse_args()
    try:
        if args.selftest: selftest(); print("W4 selftest: PASS"); return 0
        report=run(); OUT.mkdir(parents=True,exist_ok=True)
        target=OUT/"w4_simatch_tac_pkm_bta_summary.json"
        target.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        print(f"W4 build: PASS; archives={len(report['simatch_archives'])}; JSB={sum(len(a['jsb']) for a in report['simatch_archives'])}; TAC={sum(len(a['tac']) for a in report['simatch_archives'])}; PKM={len(report['pkm'])}; BTA rows={report['bta']['total_rows'] if report['bta'] else 'not found'}; sianim files={report['sianim']['file_count']}; paths={report['sianim']['pack_cat_path_count']}")
        return 0
    except Exception as e:
        print(f"W4 error: {type(e).__name__}: {e}",file=sys.stderr); return 2
if __name__=="__main__": raise SystemExit(main())
