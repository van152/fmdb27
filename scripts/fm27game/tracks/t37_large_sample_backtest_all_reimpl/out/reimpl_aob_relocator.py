#!/usr/bin/env python3
"""Read-only PE/AOB catalog generator and scanner for FM27 game_plugin.dll.

Patterns are derived from the target binary; RVAs are catalog provenance/validation
anchors, not the mechanism used to locate a pattern. No process-memory access.
"""
from __future__ import annotations
import argparse, json, mmap, re, struct, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DLL = Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll")
REPORTS = ROOT / "tracks"
OUT = Path(__file__).resolve().parent

class PE:
    def __init__(self, path):
        self.path=Path(path); self.f=self.path.open('rb'); self.mm=mmap.mmap(self.f.fileno(),0,access=mmap.ACCESS_READ)
        p=self.mm; pe=struct.unpack_from('<I',p,0x3c)[0]; opt=pe+24; n=struct.unpack_from('<H',p,pe+6)[0]; osz=struct.unpack_from('<H',p,pe+20)[0]
        self.image_base=struct.unpack_from('<Q',p,opt+24)[0]; self.size=struct.unpack_from('<I',p,opt+56)[0]; sh=opt+osz; self.sections=[]
        for i in range(n):
            o=sh+i*40; name=p[o:o+8].rstrip(b'\\0').decode('ascii','replace'); vs,va,rs,rp=struct.unpack_from('<IIII',p,o+8); ch=struct.unpack_from('<I',p,o+36)[0]
            self.sections.append(dict(name=name,va=va,vsz=vs,rs=rs,rp=rp,ch=ch))
        self.exec=[s for s in self.sections if s['ch']&0x20000000]; self.rdata=[s for s in self.sections if s['name']=='.rdata']
        self.exc_rva,self.exc_size=struct.unpack_from('<II',p,opt+112+24); self.funcs=[]
        off=self.rva2off(self.exc_rva)
        if off is not None:
            for i in range(self.exc_size//12):
                b,e,_=struct.unpack_from('<III',p,off+i*12)
                if e>b:self.funcs.append((b,e))
        self.func_starts=[x[0] for x in self.funcs]
    def close(self): self.mm.close(); self.f.close()
    def rva2off(self,rva):
        for s in self.sections:
            if s['va']<=rva<s['va']+s['rs']:return s['rp']+rva-s['va']
        return None
    def data(self,rva,n):
        o=self.rva2off(rva); return b'' if o is None else self.mm[o:o+n]
    def function_at(self,rva):
        import bisect
        i=bisect.bisect_right(self.func_starts,rva)-1
        return self.funcs[i] if i>=0 and self.funcs[i][0]<=rva<self.funcs[i][1] else None
    def section(self,rva):
        for s in self.sections:
            if s['va']<=rva<s['va']+s['rs']:return s
    def scan(self, pat, mask, ranges):
        """Fast masked scan: mmap.find the longest exact run, then verify candidates."""
        n=len(pat)
        if not n or len(mask)!=n:return []
        # Pick longest contiguous exact-byte anchor; one-byte wildcards are '?'.
        runs=[]; i=0
        while i<n:
            if mask[i]=='?': i+=1; continue
            j=i+1
            while j<n and mask[j]!='?': j+=1
            runs.append((j-i,i))
            i=j
        if not runs:return []
        runlen,runoff=max(runs)
        if runlen<8: raise ValueError(f'unsafe AOB: longest exact run is only {runlen} bytes')
        anchor=pat[runoff:runoff+runlen]; found=[]
        for s in ranges:
            lo,hi=s['va'],s['va']+s['rs']; start=self.rva2off(lo); end=self.rva2off(hi-1)
            if start is None or end is None: continue
            end+=1; pos=start
            while True:
                hit=self.mm.find(anchor,pos,end)
                if hit<0:break
                candidate=hit-runoff
                if candidate>=start and candidate+n<=end:
                    if all(mask[k]=='?' or self.mm[candidate+k]==pat[k] for k in range(n)):
                        found.append(lo+candidate-start)
                pos=hit+1
        return found

def hexrva(v):
    try:return int(v,16) if isinstance(v,str) else int(v)
    except (TypeError,ValueError):return None

def collect_function_anchors(pe):
    vals={}
    # T35's targeted core-logic evidence only. Walking every historical track
    # catalog pulls in thousands of unrelated data/UI RVAs and is prohibitively broad.
    for path in REPORTS.glob('t35*/out/*.json'): 
        try: obj=json.loads(path.read_text(encoding='utf-8'))
        except Exception: continue
        def walk(x, key=''):
            if isinstance(x,dict):
                for k,v in x.items():walk(v,k)
            elif isinstance(x,list):
                for v in x:walk(v,key)
            elif isinstance(x,str) and re.fullmatch(r'0x[0-9a-fA-F]{5,8}',x):
                r=hexrva(x); fn=pe.function_at(r) if r is not None else None
                if fn and pe.section(fn[0]) in pe.exec:
                    vals.setdefault(fn[0],set()).add(key)
        walk(obj)
    return vals

def make_pattern(pe, start, end, ranges):
    # Select the shortest exact instruction-byte prefix (16..64 B) unique in .text.
    code=pe.data(start,min(64,end-start));
    for n in range(16,min(len(code),64)+1,4):
        pat=code[:n]; hits=pe.scan(pat,'x'*n,ranges)
        if hits==[start]:return pat,'x'*n
    return code,'x'*len(code)

def build(dll):
    pe=PE(dll); funcs=collect_function_anchors(pe); entries=[]
    for rva,names in sorted(funcs.items()):
        f=pe.function_at(rva)
        if not f:continue
        pat,mask=make_pattern(pe,*f,pe.exec)
        hits=pe.scan(pat,mask,pe.exec)
        entries.append({'id':f'func_{rva:08X}','kind':'function','name':sorted(names)[0] if names else f'function_{rva:X}','aliases':sorted(names),'pattern':pat.hex(' ').upper(),'mask':mask,'expected_rva':f'0x{rva:08X}','function_end_rva':f'0x{f[1]:08X}','matches_at_build':len(hits),'unique_at_build':hits==[rva]})
    # Live singleton/pool catalog anchors. Static signature is local image bytes; runtime pointers are not embedded.
    globals_=[]
    for file in [REPORTS/'t25_live_singletons_pools/out/live_singletons.json',REPORTS/'t25_live_singletons_pools/out/active_pools_enriched.json']:
        try: obj=json.loads(file.read_text(encoding='utf-8'))
        except Exception:continue
        def walk(x):
            if isinstance(x,dict):
                r=hexrva(x.get('global_rva') or x.get('pool_rva') or x.get('rva'))
                if r is not None and pe.section(r):
                    nm=x.get('class_name') or x.get('name') or x.get('pool_name') or f'global_{r:X}'
                    sec=pe.section(r); b=pe.data(r,16)
                    # Zero-filled/BSS-like slots are not meaningful AOB anchors.
                    if len(b)==16 and sum(v!=0 for v in b)>=8:
                        globals_.append({'id':f'global_{r:08X}','kind':'global_data','name':str(nm),'expected_rva':f'0x{r:08X}','section':sec['name'],'pattern':b.hex(' ').upper(),'mask':'x'*len(b),'matches_at_build':len(pe.scan(b,'x'*len(b),[sec])),'note':'data fingerprint only; may be relocation-dependent'})
                for v in x.values():walk(v)
            elif isinstance(x,list):
                for v in x:walk(v)
        walk(obj)
    # dedupe global rows
    uniq={x['id']:x for x in globals_}; globals_=list(uniq.values())
    result={'schema':'fm27-aob-catalog-v1','build':'26797085','module':str(dll),'image_size':f'0x{pe.size:X}','image_base_preferred':f'0x{pe.image_base:X}','method':'PE exception-directory function boundaries; AOB derived from actual file bytes; no process writes','summary':{'functions':len(entries),'unique_function_signatures':sum(e['unique_at_build'] for e in entries),'global_data_anchors':len(globals_),'global_signatures_unique':sum(g['matches_at_build']==1 for g in globals_)},'functions':entries,'globals':globals_}
    pe.close(); return result

def scan(dll,catalog):
    pe=PE(dll); result=[]
    for ent in catalog.get('functions',[]):
        pat=bytes.fromhex(ent['pattern']); hits=pe.scan(pat,ent['mask'],pe.exec)
        result.append({'id':ent['id'],'name':ent['name'],'kind':'function','expected_rva':ent['expected_rva'],'matches':[f'0x{x:08X}' for x in hits],'status':'unique' if len(hits)==1 else ('missing' if not hits else 'ambiguous'),'exact_expected':len(hits)==1 and hits[0]==int(ent['expected_rva'],16)})
    for ent in catalog.get('globals',[]):
        pat=bytes.fromhex(ent['pattern']); sec=next((s for s in pe.sections if s['name']==ent['section']),None); hits=pe.scan(pat,ent['mask'],[sec] if sec else [])
        result.append({'id':ent['id'],'name':ent['name'],'kind':'global_data','expected_rva':ent['expected_rva'],'matches':[f'0x{x:08X}' for x in hits],'status':'unique' if len(hits)==1 else ('missing' if not hits else 'ambiguous'),'exact_expected':len(hits)==1 and hits[0]==int(ent['expected_rva'],16)})
    pe.close(); return result

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--dll',type=Path,default=DEFAULT_DLL); ap.add_argument('--catalog',type=Path,default=OUT/'engine_logic_catalog.json'); ap.add_argument('--build-catalog',action='store_true'); ap.add_argument('--scan',action='store_true'); ap.add_argument('--json',type=Path,default=OUT/'verify_result.json'); a=ap.parse_args()
    if a.build_catalog:
        c=build(a.dll); a.catalog.write_text(json.dumps(c,ensure_ascii=False,indent=2)+'\n',encoding='utf-8'); print(json.dumps(c['summary'],indent=2));
    if a.scan:
        c=json.loads(a.catalog.read_text(encoding='utf-8')); checks=scan(a.dll,c); passed=sum(x['exact_expected'] for x in checks); data={'all_pass':bool(checks) and passed==len(checks),'checks':checks,'summary':{'check_count':len(checks),'pass_count':passed,'fail_count':len(checks)-passed,'note':'Exact-build self scan; not a cross-version or runtime regression test.'}}
        a.json.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8'); print(json.dumps(data['summary'],indent=2)); return 0 if data['all_pass'] else 2
    return 0
if __name__=='__main__':sys.exit(main())
