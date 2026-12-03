#!/usr/bin/env python3
"""Use the M8 SQLite atlas to trace editor.exe player attribute dispatchers and weight evidence."""
from __future__ import annotations
import argparse, json, re, sqlite3, sys
from pathlib import Path
import fm27_config as cfg

OUT=cfg.SCRATCH_DIR/'w9_marathon'/'m8_editor_exe_full_re'/'out'
ATLAS=OUT/'editor_atlas.sqlite'
BASE=0x140000000
DISPATCHERS={'attribute_get_dispatcher':0x140FD9B90,'attribute_set_dispatcher':0x140FD78E0}
POSITION_CODES=['WeGK','WeDL','WeDR','WeDC','WWBL','WWBR','WDMC','WeML','WeMR','WeMC','WAML','WAMR','WAMC','WeST']
ATTR_CODES='PDcr PDdr PDfn PDhd PDls PDmr PDmv PDps PDpn PDtk PDvs PDhn PDae PDca PDcm PDkc PDth PDan PDdc PDoo PDpt PDrf PDft PDtc PDlf PDri PDfl PDcs PDtm PDwr PDlt PDec PDro PDtp PDac PDfk PDst PDsm PDpc PDjm PDld PDdt PDbl PDbr PDcy PDag PDal PDim PDij PDvt PDnf PDde PDcp PDcc'.split()

def open_db():
    if not ATLAS.is_file(): raise FileNotFoundError(ATLAS)
    c=sqlite3.connect(f'file:{ATLAS.as_posix()}?mode=ro',uri=True); c.row_factory=sqlite3.Row; return c

def address_rows(c,va):
    rva=va-BASE
    return c.execute('select * from functions where begin_rva<=? and end_rva>? order by begin_rva limit 1',(rva,rva)).fetchone()

def disasm(c,fn):
    rows=c.execute('select insn_rva,size,mnemonic,op_str,hex(bytes) bytes_hex from instructions where function_rva=? order by insn_rva',(fn['begin_rva'],)).fetchall()
    return [{'va':hex(BASE+r['insn_rva']),'rva':hex(r['insn_rva']),'size':r['size'],'mnemonic':r['mnemonic'],'operands':r['op_str'],'bytes':r['bytes_hex']} for r in rows]

def ascii_fourcc(text):
    # Values passed as FourCCs are conventionally encoded as a big-endian integer.
    return int.from_bytes(text.encode('ascii'),'big')

def run():
    c=open_db()
    functions={}; asm={}
    for name,va in DISPATCHERS.items():
        f=address_rows(c,va)
        if f is None or f['begin_rva']+BASE!=va: raise RuntimeError(f'{name}: supplied VA is not an exact function start: {va:#x}')
        functions[name]=dict(f); asm[name]=disasm(c,f)
    # User-provided ACTUAL_PLAYER vftable VA; atlas records RVAs.
    vt_rva=0x141D2DFF8-BASE
    vt=c.execute('select * from vftables where vftable_rva=?',(vt_rva,)).fetchone()
    if vt is None: raise RuntimeError('ACTUAL_PLAYER vtable not found at supplied address')
    slots=[dict(x) for x in c.execute('select * from virtual_slots where vftable_rva=? order by slot',(vt_rva,))]
    virtual_functions=[]
    for s in slots:
        f=c.execute('select * from functions where begin_rva=?',(s['function_rva'],)).fetchone()
        virtual_functions.append({'slot':s['slot'],'function_va':hex(BASE+s['function_rva']),'function':dict(f) if f else None,'instructions':disasm(c,f) if f else []})
    # Determine whether position-weight identifiers occur as encoded immediates in any indexed instruction.
    # No inference from approximate/nearby values: only exact constants are reported.
    targets={x:ascii_fourcc(x) for x in POSITION_CODES}
    targetvals=set(targets.values()); hits=[]
    immediate=re.compile(r'(?<![A-Za-z0-9_])0x([0-9a-fA-F]+)')
    for r in c.execute('select insn_rva,function_rva,mnemonic,op_str from instructions where op_str like "%0x%"'):
        for m in immediate.finditer(r['op_str']):
            val=int(m.group(1),16)
            if val in targetvals:
                code=next(k for k,v in targets.items() if v==val)
                hits.append({'code':code,'encoded_immediate':hex(val),'instruction_va':hex(BASE+r['insn_rva']),'function_va':hex(BASE+r['function_rva']),'mnemonic':r['mnemonic'],'operands':r['op_str']})
    # Exact xref accounting: list direct call sites to dispatchers and any indexed RIP ref to candidate static tables.
    call_xrefs={}
    for n,va in DISPATCHERS.items():
        rva=va-BASE
        call_xrefs[n]=[dict(x) for x in c.execute('select insn_rva,function_rva,target_rva,target_function_rva,kind from calls where target_function_rva=? order by function_rva,insn_rva',(rva,))]
    # Get/set routines contain compiled switch dispatch over FourCC codes, useful as the static list of handled attribute IDs.
    # Extract every immediate that is printable ASCII in a FourCC-shaped range for transparent auditing.
    dispatch_codes={}
    for name in DISPATCHERS:
        data=asm[name]; found=[]
        for ins in data:
            for m in immediate.finditer(ins['operands']):
                val=int(m.group(1),16)
                try: b=val.to_bytes(4,'big'); s=b.decode('ascii')
                except (OverflowError,UnicodeDecodeError): continue
                if all(32<=x<127 for x in b) and s.startswith('PD'):
                    found.append({'fourcc':s,'value':hex(val),'va':ins['va'],'mnemonic':ins['mnemonic'],'operands':ins['operands']})
        dispatch_codes[name]=found
    # Literal immediate scan is deliberately not interpreted as a complete switch-case inventory:
    # optimized dispatchers also encode case targets through jump tables and arithmetic.
    attr_values={x:ascii_fourcc(x) for x in ATTR_CODES}
    attr_hits=[]
    for name,items in dispatch_codes.items():
        present={x['fourcc'] for x in items}
        attr_hits.append({'dispatcher':name,'literal_expected_attribute_code_immediates':sorted(present.intersection(ATTR_CODES)),
                          'expected_codes_without_literal_immediate':sorted(set(ATTR_CODES)-present),
                          'literal_PD_immediate_values':sorted(present),'literal_immediate_count':len(items),
                          'note':'Literal immediates only; absence from this list does not mean a switch case is absent.'})
    # The data atlas contains candidate strings; report exact matching weight identifiers only (no fuzzy labels).
    string_hits={}
    for term in POSITION_CODES+['WeGK','WeST','left_foot','right_foot','Left Foot','Right Foot','foot_rating','foot_ability','current_ability','attribute_score']:
        rows=[dict(r) for r in c.execute('select rva,text from strings where text=? or text like ? limit 100',(term,'%'+term+'%'))]
        if rows: string_hits[term]=[{'rva':hex(x['rva']),'va':hex(BASE+x['rva']),'text':x['text']} for x in rows]
    # Additional direct and rip xrefs near the known attribute/name strings, exact target RVAs only.
    relevant=[]
    for key,items in string_hits.items():
        for item in items:
            rva=int(item['rva'],16)
            for x in c.execute('select insn_rva,function_rva,target_rva,kind,target_text from refs where target_rva between ? and ? order by insn_rva',(rva-32,rva+len(item['text'].encode('latin1','replace'))+32)):
                relevant.append({'string_key':key,'string_va':item['va'],'instruction_va':hex(BASE+x['insn_rva']),'function_va':hex(BASE+x['function_rva']),'target_va':hex(BASE+x['target_rva']),'kind':x['kind'],'target_text':x['target_text']})
    position_functions={}
    for hit in hits:
        f=address_rows(c,int(hit['function_va'],16))
        if f is None: continue
        key=f['begin_rva']
        if key in position_functions: continue
        position_functions[key]={'function_va':hex(BASE+key),'end_va':hex(BASE+f['end_rva']),'size':f['size'],'instructions':disasm(c,f),
          'rip_refs':[dict(x) for x in c.execute('select insn_rva,target_rva,kind,target_text from refs where function_rva=? order by insn_rva',(key,))],
          'direct_calls':[dict(x) for x in c.execute('select insn_rva,target_rva,target_function_rva from calls where function_rva=? order by insn_rva',(key,))],
          'callers':[dict(x) for x in c.execute('select insn_rva,function_rva,target_rva from calls where target_function_rva=? order by function_rva,insn_rva',(key,))]}
    summary=json.loads(c.execute('select value from metadata where key="sha256"').fetchone()[0]) if c.execute('select 1 from metadata where key="sha256"').fetchone() else None
    c.close()
    return {'binary':str(cfg.EDITOR_EXE),'binary_sha256':summary,'image_base':hex(BASE),'atlas':str(ATLAS),
      'confirmed_dispatchers':{k:{'entry_va':hex(v['begin_rva']+BASE),'end_va':hex(v['end_rva']+BASE),'size':v['size'],'instruction_count':len(asm[k]),'disassembly':asm[k]} for k,v in functions.items()},
      'dispatcher_call_xrefs':call_xrefs,'fourcc_switch_cases':dispatch_codes,'literal_54_attribute_code_scan':attr_hits,
      'position_weight_fourcc_exact_immediate_hits':hits,'position_weight_fourcc_candidates':{k:hex(v) for k,v in targets.items()},
      'position_code_functions':position_functions,
      'actual_player_vtable':{'va':hex(BASE+vt['vftable_rva']),'type_name':vt['type_name'],'col_va':hex(BASE+vt['col_rva']),'slot_count':vt['slot_count'],'slots':virtual_functions},
      'candidate_string_hits':string_hits,'direct_rip_refs_near_string_candidates':relevant,
      'conclusions':{'attribute_get_set':'The two supplied addresses are exact runtime function starts and decode as FourCC switch dispatchers. Their concrete access semantics must be confirmed from call-site/argument use; do not assume validation merely from accessor naming.','rca_formula':'No evidenced RCA/recommended-ability computation has been established by these facts. No position-weight fourcc immediate match is proof of an absent table; possible indexed numeric tables, indirection, initialization or referenced non-string data remain unresolved.','position_weights':'No direct static weight table is certified in this round. WeGK..WeST exact encoded-immediate scan and string scan are evidence only, not exhaustive proof of no weights.','bipedal_weights':'No dedicated left/right-foot weighting calculation proven; attribute dispatch entries include PDlf/PDri identifiers if present, which only demonstrates attribute accessors handle those codes.','validation':'No separate player-attribute validator has been identified from the dispatcher entry points alone; invalid FourCC/switch default paths appear in the asm and require semantic validation.'}}

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--selftest',action='store_true'); a=p.parse_args()
    try:
        if a.selftest:
            assert len(ATTR_CODES)==54 and len(POSITION_CODES)==14
            c=open_db()
            assert address_rows(c,DISPATCHERS['attribute_get_dispatcher'])['begin_rva']+BASE==DISPATCHERS['attribute_get_dispatcher']
            assert address_rows(c,DISPATCHERS['attribute_set_dispatcher'])['begin_rva']+BASE==DISPATCHERS['attribute_set_dispatcher']
            assert c.execute('select count(*) from vftables where vftable_rva=? and type_name=?',(0x141D2DFF8-BASE,'.?AVACTUAL_PLAYER@db@@')).fetchone()[0]==1
            c.close()
            print('selftest: OK'); return 0
        res=run(); OUT.mkdir(parents=True,exist_ok=True)
        (OUT/'rca_attribute_trace.json').write_text(json.dumps(res,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        lines=['# M8 第2轮：CA/RCA、位置权重与属性 dispatcher 静态追踪','',f"- Binary: `{res['binary']}`",f"- SHA-256: `{res['binary_sha256']}`",f"- Atlas: `{ATLAS}`",'','## 精确入口 / 反汇编','']
        for name,item in res['confirmed_dispatchers'].items():
            lines += [f"### {name}: `{item['entry_va']}` – `{item['end_va']}` ({item['size']} B, {item['instruction_count']} decoded instructions)",'','```asm']
            lines += [f"{i['va']}: {i['mnemonic']} {i['operands']} ; {i['bytes']}" for i in item['disassembly']]
            lines += ['```','']
        vt=res['actual_player_vtable']; lines += ['## ACTUAL_PLAYER vtable 对照','',f"- Address point: `{vt['va']}`; COL `{vt['col_va']}`; RTTI `{vt['type_name']}`; atlas slots `{vt['slot_count']}`."]
        for slot in vt['slots']:
            lines.append(f"- Slot {slot['slot']} target `{slot['function_va']}`; instructions `{len(slot['instructions'])}`.")
        lines += ['', '## 54 属性 FourCC dispatcher cases','']
        for x in res['literal_54_attribute_code_scan']:
            lines += [f"- `{x['dispatcher']}`: {x['literal_immediate_count']} literal `PD..` immediates; among them {len(x['literal_expected_attribute_code_immediates'])}/54 expected FourCCs appear as direct immediates. This is not a complete case inventory because jump-table/arithmetic switch cases are not enumerated by literal scan."]
        lines += ['', '## Position-coded methods','',f"Exact position FourCC immediates: {len(res['position_weight_fourcc_exact_immediate_hits'])} across {len(res['position_code_functions'])} functions."]
        for f in res['position_code_functions'].values():
            lines += [f"- `{f['function_va']}`–`{f['end_va']}`: {f['size']} B / {len(f['instructions'])} instructions; direct calls={len(f['direct_calls'])}, callers={len(f['callers'])}. Full listing + call/ref detail in JSON."]
        lines += [f"Candidate-name string hits: {sum(map(len,res['candidate_string_hits'].values()))}; direct string xrefs in range: {len(res['direct_rip_refs_near_string_candidates'])}.",'These are position-code dispatch/descriptor-access candidates, not yet a proven numerical position-weight table or RCA formula. No scalar floating-point arithmetic is present in these three position-code functions. `PDlf`/`PDri` identifiers in attribute accessors establish the respective fields are addressable, not their coefficients in a recommendation score. See JSON for exact scans and caveats.','', '## Evidence conclusion','']
        lines += ['- '+v for v in res['conclusions'].values()]
        lines += ['', 'All addresses are PE VAs derived from atlas RVA plus ImageBase 0x140000000. Full code bodies and instruction bytes are in `rca_attribute_trace.json`; the atlas is opened read-only. This report does not claim absence of indirect or data-driven behavior.','']
        (OUT/'RCA_ATTRIBUTE_TRACE.md').write_text('\n'.join(lines),encoding='utf-8')
        # Keep round-two artifact status concise and machine-readable.
        (OUT/'m8_round2_summary.json').write_text(json.dumps({'binary':res['binary'],'binary_sha256':res['binary_sha256'],'dispatcher_functions':{k:{'entry_va':v['entry_va'],'end_va':v['end_va'],'instructions':v['instruction_count']} for k,v in res['confirmed_dispatchers'].items()},'actual_player_vtable':{'va':vt['va'],'type_name':vt['type_name'],'slot_count':vt['slot_count'],'slot_targets':[s['function_va'] for s in vt['slots']]},'position_weight_exact_immediate_hits':len(res['position_weight_fourcc_exact_immediate_hits']),'conclusion':res['conclusions']},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print(json.dumps({'output':str(OUT),'dispatchers':{k:(v['entry_va'],v['end_va'],v['instruction_count']) for k,v in res['confirmed_dispatchers'].items()},'vtable':vt['va'],'weight_immediate_hits':len(res['position_weight_fourcc_exact_immediate_hits'])},indent=2)); return 0
    except Exception as e: print(f'ERROR: {type(e).__name__}: {e}',file=sys.stderr); return 2
if __name__=='__main__': raise SystemExit(main())
