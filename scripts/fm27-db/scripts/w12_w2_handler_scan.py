#!/usr/bin/env python3
"""Extract direct case-constant to object-offset stores from W6 decompilation for audit."""
import argparse, json, re, sys
from pathlib import Path
import fm27_config as cfg
SRC = cfg.SCRATCH_DIR / 'ext2_l3_semantics' / 'out' / 'ida' / 'funcs' / '140adcea0.c'
OUT = cfg.SCRATCH_DIR / 'w12_full_field_semantics' / 'w2_ntc_nation' / 'out' / 'ntc_direct_handler_cases.json'
DICT = cfg.REPORTS_DIR / 'fm27_field_dictionary.json'
def scan():
    lines=SRC.read_text(encoding='utf-8').splitlines(); out=[]
    dictionary=json.loads(DICT.read_text(encoding='utf-8'))
    labels={}
    for table in ('server/9','client/9'):
        for field in dictionary['tables'][table].get('fields',[]):
            if field.get('fourcc'): labels.setdefault(field['fourcc'],field)
    for i,line in enumerate(lines):
        m=re.search(r'case 0x([0-9a-fA-F]+):',line)
        if not m: continue
        code=int(m.group(1),16); block=[]
        for j in range(i+1,min(i+80,len(lines))):
            if re.search(r'case 0x[0-9a-fA-F]+:',lines[j]) or re.search(r'^\s*default:',lines[j]): break
            block.append(lines[j])
        text='\n'.join(block)
        stores=sorted(set(re.findall(r'\*\s*\((?:_BYTE|_WORD|_DWORD|_QWORD|float|double)\s*\*\)\s*\(a1\s*\+\s*(\d+)',text)))
        fourcc=code.to_bytes(4,'big').decode('latin1')
        label=labels.get(fourcc,{})
        out.append({'fourcc':fourcc, 'fourcc_hex':f'0x{code:08x}', 'line':i+1,'direct_object_offsets':[int(x) for x in stores], 'mem_offsets':[label.get('mem_off')] if label.get('mem_off') else [], 'official_english_name':label.get('official_english_name'),'chinese_name':label.get('chinese_name'),'xml_type':label.get('xml_type'),'evidence':'editor.exe L3 direct property dispatch/store at 0x140adcea0; label/type from schema dictionary','block_excerpt':'\n'.join(block[:12])[:1200]})
    return out
def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--selftest',action='store_true'); a=p.parse_args()
    try:
        rows=scan()
        if a.selftest:
            assert rows and all(len(r['fourcc'])==4 for r in rows)
            print(f'selftest: {len(rows)} dispatcher cases'); return 0
        OUT.write_text(json.dumps({'source':'editor.exe 0x140adcea0 decompilation at scratch/ext2_l3_semantics/out/ida/funcs/140adcea0.c','classification':'candidate direct-store mappings; not runtime-validated','cases':rows},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print(f'wrote {len(rows)} cases'); return 0
    except Exception as e: print(f'fatal: {e}',file=sys.stderr); return 2
if __name__=='__main__': raise SystemExit(main())
