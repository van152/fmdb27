#!/usr/bin/env python3
"""Focused, read-only forensic probes for the O3 JSB/CAT/TAC gaps."""
from __future__ import annotations
import hashlib,json,os,re,sys
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'scripts'),str(ROOT/'tools'/'game_engine'/'lib')]
import fm27_config as cfg
from afe_codec import Archive
from jsb_codec import decode_jsb
from tac_codec import decode_tac
from tac_semantic import decode_tac_semantic
from sianim_codec import find_path_catalog,parse_cat
OUT=cfg.SCRATCH_DIR/'w8_deep_overnight'/'o3_match_tac_pkm_sianim_deep'/'out'
def sha(b):return hashlib.sha256(b).hexdigest()
def go():
 fmf=cfg.GAME_DIR/'shared/data/simatch.fmf';a=Archive(fmf.read_bytes()); idx=next(i for i,e in enumerate(a.entries) if e.get('path')=='simatch/qme_distribution_data.jsb');raw=a.content[idx];off=40999
 lines=[f'path=simatch/qme_distribution_data.jsb size={len(raw)} sha256={sha(raw)}',f'window=[{off-256},{off+257}); reported parser failure offset={off}; raw_byte_at_offset={raw[off]:02x}', 'hex+ascii (16 bytes/line):']
 for p in range(off-256,off+257,16):
  b=raw[p:min(p+16,off+257)];lines.append(f'{p:08x}  {b.hex(" "):<47}  '+''.join(chr(x) if 32<=x<127 else '.' for x in b))
 # Parse bytes before failure at successively shorter boundaries only as diagnostic; parser state may depend on full buffer.
 try:
  nodes=decode_jsb(raw); lines.append(f'full decode unexpectedly succeeds nodes={len(nodes)}')
 except Exception as exc:
  lines.append(f'full decode error: {type(exc).__name__}: {exc}')
 # A speculative instrumented copy reports cursor/state at bytes around failure and the last consumed raw tokens.
 src=(ROOT/'tools/game_engine/lib/jsb_codec.py').read_text(encoding='utf-8')
 marker='        b = data[i]\\n'
 inject='        b = data[i]\\n        if 40800 <= i <= 41010: print(\"TRACE\",i,hex(b),\"ev\",ev,\"depth\",len(stack),\"last\",[(x.kind,str(x.value)[:36],x.raw.hex()[:96]) for x in nodes[-3:]])\\n'
 try:
  ns={'__name__':'jsb_trace_probe'};exec(compile(src.replace('        b = data[i]\\n',inject),'jsb_trace_probe','exec'),ns)
  import contextlib,io
  buf=io.StringIO()
  with contextlib.redirect_stdout(buf): ns['decode_jsb'](raw)
 except Exception as exc:
  lines.append('token trace:');lines.extend(buf.getvalue().splitlines());lines.append(f'trace stop: {type(exc).__name__}: {exc}')
 # Directly compare path sets from the two explicitly named installs (not cfg ambiguity).
 candidates=[cfg.GAME_DIR] + ([Path(os.environ['FM27_SECOND_GAME_DIR'])]
                          if os.environ.get('FM27_SECOND_GAME_DIR') else [])
 installs=[]
 for root in candidates:
  p=root/'shared/data/sianim/animations/pack.cat'
  if p.exists():
   cat=p.read_bytes();catalog=find_path_catalog(cat);installs.append({'root':str(root),'path':str(p),'size':len(cat),'sha256':sha(cat),'names':catalog['names'] if catalog else []})
 diff={}
 if len(installs)==2:
  left,right=installs
  diff={'game_v2701_only':sorted(set(left['names'])-set(right['names'])),'steam_reference_only':sorted(set(right['names'])-set(left['names'])),'counts':[len(left['names']),len(right['names'])],'duplicate_counts':[len(left['names'])-len(set(left['names'])),len(right['names'])-len(set(right['names']))]}
 # CAT headers/body sample digests and fixed-width byte histograms, without calling them a decoded index.
 cat_obs=[]
 for root in candidates:
  folder=root/'shared/data/sianim/animations'
  if folder.exists():
   for p in sorted(folder.glob('*.cat')):
    b=p.read_bytes();cat_obs.append({'root':str(root),'file':p.name,'size':len(b),'sha256':sha(b),'header':b[:64].hex(),'body_first_256':b[8:264].hex(),'body_last_128':b[-128:].hex(),'body_unique_bytes':len(set(b[8:])),'u32_zero_count_first_1m':sum(b[i:i+4]==b'\\0'*4 for i in range(8,min(len(b),1_000_008),4))})
 # Analyze tail common prefixes and size/fingerprint clusters
 tails=[]
 for i,e in enumerate(a.entries):
  if str(e.get('path','')).endswith('.tac'):
   b=a.content[i];d=decode_tac_semantic(b);t=bytes.fromhex(d['opaque_tail']['unknown_hex']);tails.append((e.get('path'),t))
 tail_clusters=Counter((len(t),t[:16].hex(),t[-16:].hex()) for _,t in tails)
 tac={'count':len(tails),'size_hist':dict(sorted(Counter(len(t) for _,t in tails).items())),'exact_tail_clusters':[{'size':k[0],'prefix16':k[1],'suffix16':k[2],'count':v} for k,v in tail_clusters.most_common()],'all_tails_sha256_hist':dict(Counter(sha(t) for _,t in tails))}
 # Static string scan in game_plugin.dll, bounded to printable ASCII sequences; report only matching context strings.
 dll=cfg.GAME_DIR/'fm_Data/Plugins/x86_64/game_plugin.dll';rawdll=dll.read_bytes(); strings=[(m.start(),m.group().decode('ascii','replace')) for m in re.finditer(rb'[ -~]{5,}',rawdll)]
 pat=re.compile(r'jsb|tactic|tactical|match|pkm|cat|anim|serialize|deserialize|formation|role|duty',re.I)
 hits=[{'offset':off,'text':s[:500]} for off,s in strings if pat.search(s)]
 result={'jsb_raw_offset_forensics':{'offset':off,'raw_byte':raw[off],'sha256':sha(raw),'size':len(raw),'window_bounds':[off-256,off+257],'trace_text_file':'jsb_40999_forensics.txt'},'sianim_pack_cat_direct_set_diff':diff,'install_cat_observations':[{k:v for k,v in x.items() if k!='names'} for x in installs],'other_cat_binary_observations':cat_obs,'tac_tail_cluster_summary':tac,'plugin_static_strings':{'dll':str(dll),'size':len(rawdll),'sha256':sha(rawdll),'printable_string_count':len(strings),'match_count':len(hits),'hits':hits[:2000]}}
 OUT.mkdir(parents=True,exist_ok=True);(OUT/'jsb_40999_forensics.txt').write_text('\n'.join(lines)+'\n',encoding='utf-8');(OUT/'o3_gap_forensics.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
 return result
if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser(description=__doc__);p.parse_args();r=go();print('FORENSICS_OK JSB window emitted; path diff',r['sianim_pack_cat_direct_set_diff'],'TAC',r['tac_tail_cluster_summary']['count'],'plugin hits',r['plugin_static_strings']['match_count'])
