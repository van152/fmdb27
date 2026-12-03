#!/usr/bin/env python3
"""Independent deep audit for JSB/TAC/PKM/sianim; offline and read-only."""
from __future__ import annotations
import argparse, hashlib, json, sys
from collections import Counter
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'scripts'),str(ROOT/'tools'/'game_engine'/'lib')]
import fm27_config as cfg
from afe_codec import Archive
from jsb_codec import decode_jsb
from tac_codec import decode_tac, encode_tac, decode_stra, encode_stra
from tac_semantic import decode_tac_semantic
from pkm_codec import decode_pkm, encode_pkm
from sianim_codec import parse_amd, parse_cat

OUT=cfg.SCRATCH_DIR/'w8_deep_overnight'/'o3_match_tac_pkm_sianim_deep'/'out'

def sha(b): return hashlib.sha256(b).hexdigest()
def main_run():
 shared=cfg.GAME_DIR/'shared'/'data'
 archives=[]; errors=[]; jsb=Counter(); tac_rows=[]; stra_rows=[]
 for ap in (shared/'simatch.fmf',shared/'simatchshared.fmf'):
  arc=Archive(ap.read_bytes()); row={'file':ap.name,'archive_sha256':sha(ap.read_bytes()),'members':len(arc.entries),'jsb':0,'tac':0,'stra':0,'failures':[]}
  for i,e in enumerate(arc.entries):
   name=str(e.get('path',e.get('name',''))); raw=arc.content[i]; ext=Path(name).suffix.lower()
   if ext=='.jsb':
    row['jsb']+=1
    try:
     nodes=decode_jsb(raw); rebuilt=b''.join(n.raw for n in nodes)
     if rebuilt!=raw: raise ValueError('encode diff')
     jsb['closed']+=1; jsb['nodes']+=len(nodes)
    except Exception as ex:
     jsb['held']+=1; row['failures'].append({'path':name,'size':len(raw),'sha256':sha(raw),'error':str(ex),'offset_context_hex':raw[40976:41024].hex() if len(raw)>41024 else None})
   elif ext=='.tac':
    row['tac']+=1
    ast=decode_tac(raw); rebuilt=encode_tac(ast)
    sem=decode_tac_semantic(raw)
    tail=sem['opaque_tail']; tac_rows.append({'archive':ap.name,'path':name,'size':len(raw),'sha256':sha(raw),'roundtrip':rebuilt==raw,'semantic_tail_offset':tail['offset'],'semantic_tail_size':len(bytes.fromhex(tail['unknown_hex'])),'semantic_tail_hex':tail['unknown_hex'][:256]})
   elif ext=='.stra':
    row['stra']+=1; ast=decode_stra(raw); stra_rows.append({'archive':ap.name,'path':name,'size':len(raw),'sha256':sha(raw),'roundtrip':encode_stra(ast)==raw,'label':ast['trailer']['label_ascii']})
  archives.append(row)
 pkm=[]
 for fname in ('match.pkm','match_female.pkm'):
  p=cfg.GAME_DIR/'data'/'game_simulation'/'test match'/fname; raw=p.read_bytes(); d=decode_pkm(raw)
  unknown=[{'offset':off,'size':len(b),'sha256':sha(b),'prefix_hex':b[:32].hex(),'suffix_hex':b[-32:].hex()} for kind,off,b in d['blocks'] if kind=='unknown']
  pkm.append({'file':fname,'size':len(raw),'sha256':sha(raw),'byte_roundtrip':encode_pkm(d)==raw,'unknown_blocks':len(unknown),'unknown_bytes':sum(x['size'] for x in unknown),'unknown_block_size_histogram':dict(sorted(Counter(x['size'] for x in unknown).items())),'unknown_block_samples':unknown[:100],'people_records':len(d['people']),'tactic_records':len(d['embedded_tactics']),'team_names':[x['name'] for x in d['teams']],'injury_entries':len(d['injury_dictionary']),'sentinels':d['sentinel_count']})
 siroot=shared/'sianim'; sianim=[]; pack_names=[]; references=Counter()
 for p in sorted(x for x in siroot.rglob('*') if x.is_file()):
  raw=p.read_bytes(); rel=p.relative_to(siroot).as_posix(); rec={'path':rel,'size':len(raw),'sha256':sha(raw)}
  if p.suffix.lower()=='.amd': rec['parse']=parse_amd(raw,p.name)
  elif p.suffix.lower()=='.cat':
   c=parse_cat(raw,p.name); rec['parse']={k:v for k,v in c.items() if k!='path_catalog'}
   if p.name=='pack.cat' and c.get('path_catalog'): pack_names=c['path_catalog']['names']; rec['path_catalog']={k:v for k,v in c['path_catalog'].items() if k!='names'}
  elif p.suffix.lower() in ('.json','.xml'):
   try: text=raw.decode('utf-8')
   except UnicodeDecodeError: text=''
   # Record textual cross-reference hits without treating names as confirmed links.
   if text:
    for token in ('skeleton','schema','clip','animation','pack.cat','.amd','.cat'): references[token]+=text.lower().count(token)
  sianim.append(rec)
 report={'version':'FM27 v27.0.1','evidence':'offline static read only; no game/editor process; no external directory writes','jsb':{'archive_counts':[{k:v for k,v in a.items() if k!='failures'} for a in archives],'closed':jsb['closed'],'held':jsb['held'],'total_nodes':jsb['nodes'],'failures':[x for a in archives for x in a['failures']]},'tac':{'count':len(tac_rows),'roundtrip_all':all(x['roundtrip'] for x in tac_rows),'semantic_tail_size_histogram':dict(sorted(Counter(x['semantic_tail_size'] for x in tac_rows).items())),'entries':tac_rows,'stra_count':len(stra_rows),'stra_roundtrip_all':all(x['roundtrip'] for x in stra_rows),'stra_entries':stra_rows},'pkm':pkm,'sianim':{'file_count':len(sianim),'files':sianim,'pack_cat_path_count':len(pack_names),'pack_cat_duplicate_count':len(pack_names)-len(set(pack_names)),'pack_cat_names':pack_names,'textual_reference_token_counts_nonsemantic':dict(references)},'limits':['JSB success here establishes tokenization and byte closure only, not a general schema.','TAC opaque tails and undocumented role/duty/mindset/bitset meanings remain unknown absent controlled or binary evidence.','PKM opaque spans are retained byte-for-byte; their payload is not asserted to be events/frames.','CAT clip payload remains opaque; path catalog names alone do not establish AMD/schema/skeleton linkage.']}
 OUT.mkdir(parents=True,exist_ok=True)
 (OUT/'o3_deep_audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
 return report

def selftest():
 assert sha(b'')=='e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'
 return True

def cli():
 ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--selftest',action='store_true'); a=ap.parse_args()
 if a.selftest: selftest(); print('SELFTEST_OK'); return 0
 try:
  r=main_run(); print('AUDIT_OK jsb=%d held=%d tac=%d pkm=%d sianim=%d'%(r['jsb']['closed'],r['jsb']['held'],r['tac']['count'],len(r['pkm']),r['sianim']['file_count'])); return 0 if r['jsb']['held']==0 and r['tac']['roundtrip_all'] and r['tac']['stra_roundtrip_all'] and all(x['byte_roundtrip'] for x in r['pkm']) else 1
 except Exception as e: print(f'FATAL {type(e).__name__}: {e}',file=sys.stderr); return 2
if __name__=='__main__': raise SystemExit(cli())
