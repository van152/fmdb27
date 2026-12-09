#!/usr/bin/env python3
"""FM27 offline skin/localisation/UnityFS helper. Writes only explicit output paths."""
from __future__ import annotations
import argparse, json, re, sys, hashlib
from pathlib import Path

# Project configuration is imported as required; paths remain user-supplied/read-only inputs.
ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "fm27game_import" / "lib"))
import fm27_config as cfg  # noqa: E402
import ltc_codec as ltc  # noqa: E402
import unityfs_codec as unity  # noqa: E402
import afe_codec as afe  # noqa: E402
import zstandard  # noqa: E402
import struct  # noqa: E402

TOKEN = re.compile(r"\[%([^\[\]#]+)#([^\[\]]*)\]")
BRACE = re.compile(r"\{([^{}]*)\}")
ANGLE = re.compile(r"<([^<>]*)>")

def validate_tokens(text: str) -> list[str]:
    errors=[]
    # Report malformed/unclosed token delimiters without interpreting unknown engine semantics.
    for left,right,label in (("[%", "]", "entity"), ("{", "}", "brace"), ("<", ">", "angle")):
        if text.count(left) != text.count(right): errors.append(f"unbalanced {label} delimiters")
    for m in TOKEN.finditer(text):
        if not m.group(1).strip() or not m.group(2).strip(): errors.append(f"empty entity/slot at character {m.start()}")
    return errors

def load_ltc(path: Path):
    raw=path.read_bytes()
    if raw[:8] != ltc.LTC_MAGIC: raw,_=ltc.inflate_ltc(raw)
    return ltc.decode_ltc(raw)

def apply_patch(obj, patch):
    if not isinstance(patch,dict) or not isinstance(patch.get("entries"),list): raise ValueError("patch must contain entries[]")
    byid={(e['key'],e['tag']):e for e in obj['entries']}; seen=set()
    for row in patch['entries']:
        key=int(row['key']); tag=int(row.get('tag',1)); ident=(key,tag)
        if ident in seen: raise ValueError(f"duplicate patch entry {ident}")
        seen.add(ident)
        if ident not in byid: raise ValueError(f"missing .ltc entry key={key} tag={tag}")
        if 'text' not in row: raise ValueError(f"missing text for {ident}")
        texts=[str(row['text'])]+[str(x) for x in row.get('variants',byid[ident].get('variants',[]))]
        for n,s in enumerate(texts):
            errs=validate_tokens(s)
            if errs: raise ValueError(f"{ident} string {n}: {'; '.join(errs)}")
        byid[ident]['text']=texts[0]; byid[ident]['variants']=texts[1:]
    plain=ltc.encode_ltc(obj); check=ltc.decode_ltc(plain)
    if ltc.encode_ltc(check)!=plain: raise ValueError("LTC encode/decode closure failed")
    return plain,len(seen)

def cmd_localize(args):
    obj=load_ltc(Path(args.input)); patch=json.loads(Path(args.patch).read_text(encoding="utf-8")); plain,changed=apply_patch(obj,patch)
    output=Path(args.output); output.parent.mkdir(parents=True,exist_ok=True)
    output.write_bytes(ltc.pack_ltc(plain) if args.compress else plain)
    print(json.dumps({"changed_entries":changed,"output":str(output),"plain_sha256":hashlib.sha256(plain).hexdigest(),"compressed":args.compress},ensure_ascii=False))

def parse_fmf(raw):
    prefix=afe.DBC4 if raw.startswith(afe.DBC4+afe.MAGIC) else b''; body=raw[len(prefix):]
    if not body.startswith(afe.MAGIC): raise ValueError('not FMF v8')
    toc,base=(9+x for x in struct.unpack_from('<QQ',body,9))
    if not (25<=base<=toc<=len(body)-9 and body[toc:toc+9]==afe.MAGIC): raise ValueError('bad FMF offsets')
    extra=body[25:base]; toc_frame=body[toc+9:]; toc_plain,toc_kind=afe.inflate(toc_frame)
    tree,used=afe.parse_directory_tree(toc_plain)
    if used!=len(toc_plain) or afe.serialize_directory_tree(tree)!=toc_plain: raise ValueError('FMF TOC closure failure')
    entries=list(afe.flatten_files(tree)); order=sorted(range(len(entries)),key=lambda i:entries[i]['offset'])
    ranges=[]; cursor=base
    for i in order:
        ent=entries[i]; start=base+ent['offset']; end=start+ent['packed_size']
        if not(cursor<=start<=end<=toc): raise ValueError(f"invalid FMF extent: {ent['path']}")
        ranges.append((i,body[cursor:start],body[start:end])); cursor=end
    return {'prefix':prefix,'extra':extra,'tree':tree,'entries':entries,'order':order,'ranges':ranges,'tail':body[cursor:toc],'toc_kind':toc_kind,'toc_plain':toc_plain,'raw':raw}

def unpack_member(frame):
    try: return ltc.inflate_ltc(frame)[0]
    except Exception:
        plain,kind=afe.inflate(frame); return plain

def repack_fmf(parsed, replacement_index, new_plain):
    by_index={i:(gap,frame) for i,gap,frame in parsed['ranges']}; entries=list(afe.flatten_files(parsed['tree'])); body=bytearray()
    for i in parsed['order']:
        ent=entries[i]; gap,frame=by_index[i]; body.extend(gap)
        if i==replacement_index: frame=ltc.pack_ltc(new_plain)
        ent.update(offset=len(body),packed_size=len(frame),size=(len(new_plain) if i==replacement_index else ent['size']))
        body.extend(frame)
    body.extend(parsed['tail']); toc_plain=afe.serialize_directory_tree(parsed['tree']); toc_frame=afe.compress(toc_plain,parsed['toc_kind'])
    return afe.assemble(parsed['prefix'],parsed['extra'],body,toc_frame)

def cmd_fmf_patch(args):
    src=Path(args.input); raw=src.read_bytes(); parsed=parse_fmf(raw); wanted=args.member.replace('\\','/').casefold()
    candidates=[i for i,e in enumerate(parsed['entries']) if e['path'].replace('\\','/').casefold()==wanted]
    if len(candidates)!=1: raise ValueError(f"member match count {len(candidates)}; use exact archive path")
    idx=candidates[0]; entry=parsed['entries'][idx]
    plain=unpack_member(dict((i,(g,f)) for i,g,f in parsed['ranges'])[idx][1])
    obj=ltc.decode_ltc(plain); patch=json.loads(Path(args.patch).read_text(encoding='utf-8')); new_plain,changed=apply_patch(obj,patch)
    result=repack_fmf(parsed,idx,new_plain)
    verified=parse_fmf(result); vf=next(frame for i,g,frame in verified['ranges'] if i==idx); check_plain=unpack_member(vf)
    if check_plain!=new_plain: raise ValueError('repacked target member readback mismatch')
    for i,g,f in parsed['ranges']:
        if i!=idx:
            gf=next(frame for j,gg,frame in verified['ranges'] if j==i)
            if gf!=f: raise ValueError(f"untouched member frame changed: {parsed['entries'][i]['path']}")
    out=Path(args.output); out.parent.mkdir(parents=True,exist_ok=True); out.write_bytes(result)
    print(json.dumps({'member':entry['path'],'changed_entries':changed,'source_bytes':len(raw),'output_bytes':len(result),'source_sha256':hashlib.sha256(raw).hexdigest(),'output_sha256':hashlib.sha256(result).hexdigest(),'target_plain_sha256':hashlib.sha256(new_plain).hexdigest(),'untouched_member_frames_byte_exact':True,'readback':True,'output':str(out)},ensure_ascii=False))

def cmd_skin(args):
    root=Path(args.root).resolve(); out=Path(args.output)
    out.mkdir(parents=True,exist_ok=True)
    manifest={"Name":args.name,"Sheets":["styles/main.uss"]}
    (out/"skin.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    (out/"styles").mkdir(exist_ok=True)
    (out/"styles"/"main.uss").write_text("/* FM27 Lattice skin starter: selectors/properties require in-game verification. */\n",encoding="utf-8")
    resolved=(out/"styles"/"main.uss").resolve()
    try: resolved.relative_to(out.resolve())
    except ValueError: raise ValueError("generated sheet escaped output directory")
    print(json.dumps({"output":str(out.resolve()),"manifest":manifest,"root_argument":str(root),"status":"template only; schema keys/loader confirmed, visual application unverified"},ensure_ascii=False))

def cmd_bundle(args):
    src=Path(args.input); raw=src.read_bytes(); parsed=unity.parse_unityfs(raw)
    names=[x['path'] for x in parsed['directories']]
    if args.list:
        print(json.dumps({"format":parsed.get("format"),"files":names},ensure_ascii=False,indent=2)); return
    name,cab=unity.extract_cab(parsed,args.cab)
    out=Path(args.output); out.mkdir(parents=True,exist_ok=True)
    dest=out/(Path(name).name+".bytes"); dest.write_bytes(cab)
    print(json.dumps({"entry":name,"cab_sha256":hashlib.sha256(cab).hexdigest(),"cab_path":str(dest),"bytes":len(cab),"note":"extraction/probe only; no generic asset replacement or Unity bundle rewrite claimed"},ensure_ascii=False))

def selftest():
    assert validate_tokens("[%team#1-short] {s} <b>x</b>")==[]
    assert validate_tokens("[%team#]")
    # Synthetic record validates the codec path independently of installed game assets.
    o={"name":"test","version":ltc.LTC_DATA_VERSION,"flags":0,"entries":[{"id":(1<<28)|42,"key":42,"tag":1,"offset_flag":0,"text":"Hi [%team#1]","variants":[]}],"table_blocks":[[],[]]}
    b=ltc.encode_ltc(o); assert ltc.encode_ltc(ltc.decode_ltc(b))==b
    packed=ltc.pack_ltc(b); plain,_=ltc.inflate_ltc(packed); assert plain==b
    fmf=afe.resource_fmf('languages',{'english.ltc':b,'config.xml':b'<config/>'})
    parsed=parse_fmf(fmf); target=next(i for i,e in enumerate(parsed['entries']) if e['path'].endswith('english.ltc'))
    replacement,n=apply_patch(ltc.decode_ltc(b),{'entries':[{'key':42,'tag':1,'text':'Changed [%team#1]'}]})
    rebuilt=repack_fmf(parsed,target,replacement); reread=parse_fmf(rebuilt)
    target_frame=next(f for i,g,f in reread['ranges'] if i==target)
    assert unpack_member(target_frame)==replacement
    oldframes={i:f for i,g,f in parse_fmf(fmf)['ranges']}
    assert all(f==oldframes[i] for i,g,f in reread['ranges'] if i!=target)
    assert len(cfg.REPO_ROOT.parts)>0
    print("O9 selftest OK: tokens, LTC exact roundtrip, indexed Zstd, synthetic FMF extract-patch-repack-readback, untouched frames exact, config import")

def main():
    if sys.argv[1:] == ["--selftest"]:
        selftest(); return 0
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest="cmd",required=True)
    q=sub.add_parser("localize",help="apply JSON patch to LTC; input can be plain LTC or indexed zstd member"); q.add_argument("input");q.add_argument("patch");q.add_argument("output");q.add_argument("--compress",action="store_true");q.set_defaults(func=cmd_localize)
    q=sub.add_parser("fmf-patch",help="extract, patch an LTC member, and rebuild FMF with untouched member frames preserved"); q.add_argument("input");q.add_argument("member",help="exact archive member path, e.g. languages/english.ltc");q.add_argument("patch");q.add_argument("output");q.set_defaults(func=cmd_fmf_patch)
    q=sub.add_parser("skin-template",help="generate a minimal Lattice skin directory");q.add_argument("output");q.add_argument("--name",default="My FM27 Skin");q.add_argument("--root",default=".");q.set_defaults(func=cmd_skin)
    q=sub.add_parser("bundle-probe",help="list/extract UnityFS CAB only; never modifies input");q.add_argument("input");q.add_argument("--list",action="store_true");q.add_argument("--cab");q.add_argument("--output",default="out");q.set_defaults(func=cmd_bundle)
    a=p.parse_args()
    try:a.func(a);return 0
    except Exception as e: print(f"O9 error: {e}",file=sys.stderr);return 2
if __name__=="__main__": raise SystemExit(main())
