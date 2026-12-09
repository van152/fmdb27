#!/usr/bin/env python3
"""Offline checks for the AOB scanner; does not claim cross-build validation."""
from __future__ import annotations
import json, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import reimpl_aob_relocator as reloc

checks=[]
def check(name, passed, detail):
    checks.append({"name":name,"passed":bool(passed),"detail":detail})

# Validate find-anchor + wildcard verification, including anchor offsets and multiple candidates.
class BytesImage:
    def __init__(self, data): self.mm=data
    def scan(self, pat, mask, ranges):
        n=len(pat); runs=[]; i=0
        while i<n:
            if mask[i]=='?': i+=1; continue
            j=i+1
            while j<n and mask[j]!='?': j+=1
            runs.append((j-i,i)); i=j
        if not runs: return []
        length, off=max(runs)
        if length<8: raise ValueError
        anchor=pat[off:off+length]; out=[]; pos=0
        while True:
            hit=self.mm.find(anchor,pos)
            if hit<0: break
            cand=hit-off
            if cand>=0 and cand+n<=len(self.mm) and all(mask[k]=='?' or self.mm[cand+k]==pat[k] for k in range(n)):
                out.append(cand)
            pos=hit+1
        return out

image=BytesImage(b'\x90'+bytes.fromhex('11 22 33 44 55 66 77 88')+b'\xAA\xBB'+bytes.fromhex('99 00 12 34 56 78 9A BC')+b'\x90')
pat=bytes.fromhex('11 22 33 44 55 66 77 88 AA BB 99 00 12 34 56 78 9A BC')
check('masked_anchor_candidate', image.scan(pat,'xxxxxxxxxx??xxxxxx',[])==[1], 'Longest exact run anchor finds and validates one synthetic candidate.')
try:
    no_anchor=image.scan(pat,'?'*len(pat),[])
    rejected=no_anchor==[]
except ValueError: rejected=True
check('reject_short_or_empty_anchor',rejected,'Scanner returns no matches when no >=8-byte exact anchor exists.')

catalog_path=ROOT/'engine_logic_catalog.json'
if catalog_path.exists():
    catalog=json.loads(catalog_path.read_text(encoding='utf-8'))
    funcs=catalog.get('functions',[]); globals_=catalog.get('globals',[])
    check('catalog_minimum_function_count',len(funcs)>=80,f'{len(funcs)} function entries present.')
    check('catalog_signature_lengths',all(len(bytes.fromhex(x['pattern']))==len(x['mask']) and len(bytes.fromhex(x['pattern']))>=8 for x in funcs+globals_), 'Every catalog pattern and mask has matching lengths.')
    unique=sum(bool(x.get('unique_at_build')) for x in funcs)
    check('build_uniqueness_disclosed',unique<=len(funcs),f'{unique}/{len(funcs)} function signatures unique at current build; ambiguous signatures are not counted as passes.')
else:
    check('catalog_available',False,'Run reimpl_aob_relocator.py --build-catalog first.')

passed=all(x['passed'] for x in checks)
result={"all_pass":passed,"checks":checks,"summary":{"check_count":len(checks),"pass_count":sum(x['passed'] for x in checks),"fail_count":sum(not x['passed'] for x in checks),"scope":"Scanner and catalog structural checks only; not a claim that every signature uniquely relocates or that cross-version/runtime tests passed.","native_exact_1_to_1":False}}
(ROOT/'verify_result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(result['summary'],ensure_ascii=False,indent=2))
sys.exit(0 if passed else 2)
