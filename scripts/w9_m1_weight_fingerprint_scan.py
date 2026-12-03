#!/usr/bin/env python3
"""Read-only static fingerprint search of FM27 binaries and plugin RVA atlas."""
from __future__ import annotations
import argparse,json,sqlite3,sys,struct,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent)); import fm27_config as cfg
import pefile
DEFAULT_OUT=cfg.SCRATCH_DIR/'w9_marathon'/'m1_ca_rca_exact_solver'/'out'
ATLAS=cfg.SCRATCH_DIR/'w8_deep_overnight'/'o4_plugin_v2701_rva_atlas'/'out'/'v2701_plugin_atlas.sqlite'

def pe_search(path,candidates):
 pe=pefile.PE(str(path),fast_load=True); data=path.read_bytes(); matches=[]; sections=[]
 for s in pe.sections:
  name=s.Name.rstrip(b'\0').decode('ascii','replace'); chars=s.Characteristics
  if not(chars & 0x40000000) or chars & 0x20000000: continue
  raw=s.PointerToRawData; size=min(s.SizeOfRawData,len(data)-raw); blob=data[raw:raw+size]
  sections.append({'name':name,'rva':hex(s.VirtualAddress),'raw_size':size,'characteristics':hex(chars)})
  for label,pattern in candidates:
   start=0
   while len(pattern)>=8 and True:
    at=blob.find(pattern,start)
    if at<0: break
    matches.append({'fingerprint':label,'section':name,'rva':hex(s.VirtualAddress+at),'file_offset':hex(raw+at),'matched_bytes':len(pattern)})
    start=at+1
    if len(matches)>=20000: break
 return {'path':str(path),'size':len(data),'sha256':hashlib.sha256(data).hexdigest(),'readonly_sections_scanned':sections,'exact_hits':matches,'hit_count':len(matches),'hit_list_capped':len(matches)>=20000}
def candidates(results):
 out=[]
 for pos in ('GK','ST'):
  for model in ('nnls','ridge','ols'):
   co=results['by_position'][pos]['targets']['CA'][model]['weights']; vals=list(co.values())
   # Contiguous 8-float slices in the empirically ordered attribute vector, raw and unit-sum variants.
   for i in range(0,len(vals)-7,4):
    v=vals[i:i+8]; label=f'{pos}.CA.{model}.attrs[{i}:{i+8}].raw'
    for fmt in ('f','d'):
     try: out.append((label+'.'+fmt,struct.pack('<'+fmt*len(v),*v)))
     except (OverflowError,struct.error): pass
    positive=[max(0,x) for x in v]; total=sum(positive)
    if total:
     q=[x/total for x in positive]
     for fmt in ('f','d'):
      out.append((label+'.positive_unit_sum.'+fmt,struct.pack('<'+fmt*len(q),*q)))
 return out

def atlas_query(path):
 c=sqlite3.connect(f'file:{path.as_posix()}?mode=ro',uri=True); c.row_factory=sqlite3.Row
 strings=[dict(r) for r in c.execute("select rva,text,subsystems from strings where upper(text) like '%WEGK%' or upper(text) like '%WEST%' or upper(text) like '%WECA%' or upper(text) like '%WERC%' or upper(text) like '%RCA%' or upper(text) like '%CURRENT_ABILITY%' limit 500")]
 refs=[dict(r) for r in c.execute("select insn_rva,target_rva,fn_rva,kind,target_text from refs where upper(target_text) like '%WEGK%' or upper(target_text) like '%WEST%' or upper(target_text) like '%WECA%' or upper(target_text) like '%WERC%' or upper(target_text) like '%CURRENT_ABILITY%' or upper(target_text) like '%POTENTIAL_ABILITY%' limit 1000")]
 calls=[dict(r) for r in c.execute("select insn_rva,target_rva,fn_rva,target_fn,kind from calls where fn_rva between ? and ? limit 1000",(79874064-65536,79874064+65536))]
 anchors=[dict(r) for r in c.execute('select * from anchors')]; meta=dict(c.execute('select key,value from metadata')); c.close()
 return {'atlas':str(path),'metadata':meta,'weight_name_strings':strings,'weight_name_refs':refs,'calls_near_ca_pa_initializer_candidate_rva':calls,'anchors':anchors,'note':'Atlas is RVA/string/reference metadata, not decompiled function bodies; absent labels or refs do not prove absence of a weight implementation.'}
def run(out):
 rpath=out/'results.json'; results=json.loads(rpath.read_text(encoding='utf-8')); pats=candidates(results)
 targets=[('game_plugin.dll',cfg.GAME_PLUGIN_DLL),('editor.exe',cfg.EDITOR_EXE)]; binres=[]
 for name,path in targets:
  if not path.is_file(): binres.append({'path':str(path),'error':'file not found'}); continue
  binres.append({'name':name,**pe_search(path,pats)})
 atlas=atlas_query(ATLAS)
 result={'purpose':'Read-only exact byte-signature screening only; regression coefficients are observational estimates and not validated engine constants.','fingerprint_method':'8 adjacent estimated coefficients from GK/ST CA NNLS/Ridge/OLS vectors; little-endian float32/float64 exact bytes; positive-part unit-sum variants. Scanned PE readable, non-executable sections.','candidate_signature_count':len(pats),'binaries':binres,'plugin_atlas':atlas,'interpretation':'A hit is only a byte coincidence until code references, data layout, and runtime semantics validate it. Zero hits are inconclusive because actual tables may use transformed/integer/packed values, unrelated order, or computed constants.'}
 (out/'round3_static_search.json').write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf-8')
 lines=['# 第3轮：权重指纹静态搜索','',f"Generated {len(pats)} exact candidate signatures from round-1 observational regressions.",'','## Binary scan','']
 for b in binres: lines.append(f"- {b.get('name',b['path'])}: {b.get('hit_count','N/A')} exact byte coincidences"+(' (hit list capped at 20,000; not an exhaustive count)' if b.get('hit_list_capped') else '')+f"; SHA-256 `{b.get('sha256','')}`; scanned sections: {', '.join(x['name'] for x in b.get('readonly_sections_scanned',[]))}; "+(b.get('error','')))
 lines += ['',f"## RVA atlas `{ATLAS}`",'',f"- Weight-name strings: {len(atlas['weight_name_strings'])}; matching direct refs: {len(atlas['weight_name_refs'])}; calls near initializer candidate: {len(atlas['calls_near_ca_pa_initializer_candidate_rva'])}.",'','Search uses case-insensitive `WeGK/WeST/WeCA/WeRC/RCA/Current Ability` labels; atlas metadata is not function decompilation.','', '## Evidence caveats','', '- The first-round coefficients are predictive regression estimates, not engine weights; using them as signatures is exploratory, not validated identification.', '- No exact byte hits do not disprove a weight table. A hit does not establish semantics without cross-references and data-flow confirmation.', '- No executable was launched, attached, or modified. All binaries and atlas DB were opened read-only.','']
 (out/'ROUND3_REPORT.md').write_text('\n'.join(lines),encoding='utf-8')
def main():
 ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--out',type=Path,default=DEFAULT_OUT); ap.add_argument('--selftest',action='store_true'); a=ap.parse_args()
 if a.selftest: assert len(candidates({'by_position':{p:{'targets':{'CA':{m:{'weights':{str(i):float(i+1) for i in range(54)}} for m in ('nnls','ridge','ols')}}} for p in ('GK','ST')}}))>0; print('selftest OK'); return 0
 try: run(a.out)
 except Exception as e: print(f'failed: {e}',file=sys.stderr); return 1
 print('Wrote static search report'); return 0
if __name__=='__main__': raise SystemExit(main())
