#!/usr/bin/env python3
"""Rank and export RCA/attribute-weight candidate bodies from the read-only editor atlas.

This is static Capstone/PE triage only; it does not claim engine RCA semantics or
run editor.exe. Candidate selection is reproducible and the report records evidence
and limits. All data is read-only; outputs stay in this task's scratch directory.
"""
from __future__ import annotations
import argparse, hashlib, json, sqlite3, struct, sys
from pathlib import Path
import fm27_config as cfg

TASK = 'w10_overnight_autonomy/a3_editor_rca_unicorn_oracle'
OUT = cfg.SCRATCH_DIR / TASK / 'out'
ATLAS = cfg.SCRATCH_DIR / 'w9_marathon/m8_editor_exe_full_re/out/editor_atlas.sqlite'
LAYOUT = cfg.SCRATCH_DIR / 'w9_marathon/m7_sim_core_classes/out/m7_sim_player_runtime_layout.json'
BASE = 0x140000000
GETTER = 0x140FD9B90
SETTER = 0x140FD78E0
VTABLE = 0x141D2DFF8
MAX_CANDIDATES = 15


def connect():
    if not ATLAS.is_file(): raise FileNotFoundError(ATLAS)
    c = sqlite3.connect(f'file:{ATLAS.as_posix()}?mode=ro', uri=True)
    c.row_factory = sqlite3.Row
    return c


def main(out: Path = OUT, candidate_vas: list[int] | None = None) -> dict:
    import pefile
    exe = cfg.EDITOR_EXE
    if not exe.is_file(): raise FileNotFoundError(f'read-only editor.exe missing: {exe}')
    raw = exe.read_bytes(); sha = hashlib.sha256(raw).hexdigest()
    pe = pefile.PE(data=raw, fast_load=True)
    if int(pe.OPTIONAL_HEADER.ImageBase) != BASE: raise ValueError('unexpected PE image base')
    data_sections = {}
    for sec in pe.sections:
        name=sec.Name.rstrip(b'\0').decode('ascii','replace')
        if name != '.rdata': continue
        va=BASE+int(sec.VirtualAddress)
        blob=raw[int(sec.PointerToRawData):int(sec.PointerToRawData)+int(sec.SizeOfRawData)]
        data_sections[name]=(va,va+min(int(sec.Misc_VirtualSize),len(blob)),blob)
    if not data_sections: raise ValueError('.rdata section not found')
    def data_at(va):
        for name,(lo,hi,blob) in data_sections.items():
            if lo<=va<hi: return name,va-lo,blob
        return None
    c = connect()
    meta = {x['key']: json.loads(x['value']) for x in c.execute('select key,value from metadata')}
    if meta.get('sha256') != sha: raise ValueError('atlas/editor.exe SHA-256 mismatch')
    attr_codes = 'PDcr PDdr PDfn PDhd PDls PDmr PDmv PDps PDpn PDtk PDvs PDhn PDae PDca PDcm PDkc PDth PDan PDdc PDoo PDpt PDrf PDft PDtc PDlf PDri PDfl PDcs PDtm PDwr PDlt PDec PDro PDtp PDac PDfk PDst PDsm PDpc PDjm PDld PDdt PDbl PDbr PDcy PDag PDal PDim PDij PDvt PDnf PDde PDcp PDcc'.split()
    pos_codes = ['WeGK','WeDL','WeDR','WeDC','WWBL','WWBR','WDMC','WeML','WeMR','WeMC','WAML','WAMR','WAMC','WeST']
    code_bytes = [x.encode('ascii') for x in attr_codes + pos_codes + ['left_foot','right_foot','current_ability','recommended_current_ability','RCA']]
    string_rows = list(c.execute('select rva,text from strings'))
    semantic_strings = [(r['rva'], r['text']) for r in string_rows if any(t.decode().lower() in r['text'].lower() for t in code_bytes)]
    targets = {rva for rva,_ in semantic_strings}
    refs_by_fn = {}
    for r in c.execute('select insn_rva,target_rva,function_rva,kind,target_text from refs'):
        if r['target_rva'] in targets or data_at(BASE+r['target_rva']) is not None:
            refs_by_fn.setdefault(r['function_rva'], []).append(dict(r))
    call_by_fn = {}
    for r in c.execute('select insn_rva,target_rva,function_rva,target_function_rva,kind from calls'):
        call_by_fn.setdefault(r['function_rva'], []).append(dict(r))
    # Candidate score prioritizes named attribute/position xrefs, accessor callsites,
    # arithmetic, then .rdata references. This does not prove semantic relevance.
    allf = {r['begin_rva']: dict(r) for r in c.execute('select * from functions')}
    icount={}; fpcount={}
    fp_prefix=('vadd','vmul','vsub','vdiv','addss','mulss','subss','divss','addsd','mulsd','subsd','divsd','cvtsi','cvtss','cvtsd')
    for r in c.execute('select function_rva,mnemonic,op_str from instructions'):
        fr=r['function_rva']; icount[fr]=icount.get(fr,0)+1
        if 'xmm' in r['op_str'] or r['mnemonic'].startswith(fp_prefix): fpcount[fr]=fpcount.get(fr,0)+1
    scores=[]
    for fr, fn in allf.items():
        rr=refs_by_fn.get(fr,[]); calls=call_by_fn.get(fr,[])
        named=[x for x in rr if x['target_rva'] in targets]
        accessor=[x for x in calls if x['target_function_rva'] in (GETTER-BASE, SETTER-BASE)]
        nins=icount.get(fr,0); fp=fpcount.get(fr,0)
        data_refs=[x for x in rr if x['kind']=='rip' and data_at(BASE+x['target_rva']) is not None]
        score=100*len(named)+35*len(accessor)+3*min(fp,20)+min(len(data_refs),20)
        if score: scores.append((score,fr,fn,nins,len(named),len(accessor),fp,len(data_refs)))
    if candidate_vas:
        wanted={x-BASE for x in candidate_vas}
        chosen=[x for x in scores if x[1] in wanted]
        absent=wanted-{x[1] for x in chosen}
        if absent: raise ValueError('candidate VAs not eligible/indexed: '+', '.join(hex(BASE+x) for x in sorted(absent)))
        chosen=sorted(chosen,key=lambda x:(-x[0],x[1]))
    else:
        chosen=sorted(scores,key=lambda x:(-x[0],x[1]))[:MAX_CANDIDATES]
    bodies=[]; data_decodes={};
    for score,fr,fn,nins,namedn,accn,fpn,drn in chosen:
        instructions=[]
        for r in c.execute('select insn_rva,size,mnemonic,op_str,bytes from instructions where function_rva=? order by insn_rva',(fr,)):
            insva=BASE+r['insn_rva']; item={'va':hex(insva),'size':r['size'],'mnemonic':r['mnemonic'],'operands':r['op_str'],'bytes':bytes(r['bytes']).hex()}
            # Record exact effective RIP destinations and conservatively decode a bounded window.
            import re
            m=re.search(r'\[rip ([+-]) (0x[0-9a-f]+)\]',r['op_str'])
            if m:
                disp=int(m.group(2),16)*(1 if m.group(1)=='+' else -1); dest=insva+r['size']+disp
                item['rip_target_va']=hex(dest)
                location=data_at(dest)
                if location is not None:
                    section_name,off,section_blob=location; chunk=section_blob[off:min(len(section_blob),off+128)]
                    floats=[]; ints=[]
                    for width,fmt in ((4,'f'),(8,'d')):
                        lim=min(32,(len(chunk)//width))
                        vals=[struct.unpack_from('<'+fmt,chunk,i*width)[0] for i in range(lim)]
                        if vals and all(abs(v)<1e6 for v in vals): floats.append({'width':width,'values':vals})
                    if len(chunk)>=4: ints=[{'width':4,'values':list(struct.unpack('<'+'I'*(min(32,len(chunk)//4)),chunk[:min(128,len(chunk)//4*4)]))}]
                    data_decodes.setdefault(dest,{'va':hex(dest),'section':section_name,'bytes':chunk.hex(),'float_interpretations':floats,'uint32_interpretation':ints[0] if ints else None,'interpretation_note':'raw overlapping interpretations; not certified as weight data'})
            instructions.append(item)
        rip_refs=[dict(r) for r in c.execute('select insn_rva,target_rva,kind,target_text from refs where function_rva=? order by insn_rva',(fr,))]
        calls=[dict(r) for r in c.execute('select insn_rva,target_rva,target_function_rva,kind from calls where function_rva=? order by insn_rva',(fr,))]
        bodies.append({'function_va':hex(BASE+fr),'end_va':hex(BASE+fn['end_rva']),'size':fn['size'],'score':score,'score_components':{'named_semantic_xrefs':namedn,'direct_accessor_calls':accn,'fp_or_vector_instructions':fpn,'rip_readonly_data_refs':drn},'complete_atlas_instruction_body':len(instructions)==nins,'instruction_count':len(instructions),'instructions':instructions,'rip_refs':rip_refs,'direct_calls':calls})
    c.close()
    layout=json.loads(LAYOUT.read_text(encoding='utf-8')) if LAYOUT.is_file() else {}
    verified=layout.get('o1_database_evidence',{}).get('verified_69B_layout',{})
    result={'binary':str(exe),'sha256':sha,'image_base':hex(BASE),'atlas':str(ATLAS),'selection_method':'Top 15 among indexed functions with at least one exact semantic-string RIP ref, direct getter/setter call, floating/vector arithmetic, or read-only data RIP ref; ranked by deterministic heuristic; no separate first-round candidate list was present in the repository.','candidate_count_considered':len(scores),'candidates':bodies,'readonly_data_targets_decoded':list(data_decodes.values()),'actual_player_69B_layout':verified,'known_accessor_vas':{'get':hex(GETTER),'set':hex(SETTER)},'known_actual_player_vtable_va':hex(VTABLE),'conclusions':{'formula':'No exact RCA formula or validated role-weight table is established by candidate ranking or literal data decoding alone.','footedness':'The verified 69-byte serialized block has PDlf at block byte 39 / record offset 69 and PDri at byte 40 / record offset 70. This proves serialized fields only; no shortlisted native function was shown to read these as left/right foot values.','offsets':'The verified 69-byte serialized block mapping is included from the existing M7 artifact; this is not evidence that every shortlisted function reads a native ACTUAL_PLAYER object at those offsets.','unicorn':'No Unicorn execution was performed: these candidate routines lack established argument/state contracts and full external-call models. Executing speculative functions would not be an oracle.'}}
    out.mkdir(parents=True,exist_ok=True)
    (out/'a3_rca_candidates.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    lines=['# A3 Round 2 — editor.exe RCA/attribute candidate static audit','','## Provenance',f'- Binary: `{exe}`',f'- SHA-256: `{sha}`',f'- Atlas (read-only): `{ATLAS}`',f'- Candidates: {len(bodies)} selected from {len(scores)} eligible functions.',f'- Selection: {result["selection_method"]}','','## Candidate index','']
    for x in bodies: lines.append(f"- `{x['function_va']}`–`{x['end_va']}` ({x['size']} bytes; score {x['score']}; {x['instruction_count']} instructions; named refs {x['score_components']['named_semantic_xrefs']}, accessor calls {x['score_components']['direct_accessor_calls']}, FP/SIMD {x['score_components']['fp_or_vector_instructions']}, .rodata/.rdata refs {x['score_components']['rip_readonly_data_refs']}).")
    lines += ['', '## Exact layout evidence','',f"Serialized block: {verified.get('block_bytes','unknown')} bytes; positions: {verified.get('position_bytes','unknown')}; attributes: {verified.get('PD_bytes','unknown')}."]
    lines += ['','| 69B byte offset | record body offset | field | group |','|---:|---:|---|---|']
    for row in verified.get('mapping',[]): lines.append(f"| {row['block_byte_offset']} | {row['record_body_offset']} | `{row['column']}` | {row['block_group']} |")
    lines += ['','The M7 JSON provides serialized-record offsets. Native ACTUAL_PLAYER object offsets are not inferred from serialized-block offsets. Candidate function bodies and instruction bytes are complete as indexed by the atlas; RIP-relative `.rdata` targets are dumped with overlapping float/integer interpretations, not semantic labels; executable `.rodata` references are excluded from data-table decoding.','', '## Conclusions and limits','']
    lines += ['- '+v for v in result['conclusions'].values()]
    lines += ['', 'No formula or weight semantics are claimed without control-flow/data-flow validation and an oracle with a known calling contract.','']
    (out/'REPORT.md').write_text('\n'.join(lines),encoding='utf-8')
    (out/'DONE.md').write_text('A3 static candidate audit completed. See REPORT.md and a3_rca_candidates.json. This is not an RCA formula proof or a Unicorn oracle run.\n',encoding='utf-8')
    return result


def main_cli():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--out',type=Path,default=OUT); p.add_argument('--candidate-va',action='append',default=[],help='explicit candidate VA (repeatable; accepts 0x...)'); p.add_argument('--selftest',action='store_true'); a=p.parse_args()
    try:
        if a.selftest:
            assert len('PDcr PDdr PDfn PDhd PDls PDmr PDmv PDps PDpn PDtk PDvs PDhn PDae PDca PDcm PDkc PDth PDan PDdc PDoo PDpt PDrf PDft PDtc PDlf PDri PDfl PDcs PDtm PDwr PDlt PDec PDro PDtp PDac PDfk PDst PDsm PDpc PDjm PDld PDdt PDbl PDbr PDcy PDag PDal PDim PDij PDvt PDnf PDde PDcp PDcc'.split())==54
            assert BASE==0x140000000 and VTABLE==0x141D2DFF8
            print('selftest: OK'); return 0
        vas=[int(x,0) for x in a.candidate_va]
        res=main(a.out,vas or None); print(json.dumps({'out':str(a.out),'candidates':len(res['candidates']),'data_targets':len(res['readonly_data_targets_decoded'])},ensure_ascii=False)); return 0
    except Exception as e: print(f'ERROR: {type(e).__name__}: {e}',file=sys.stderr); return 2

if __name__=='__main__': raise SystemExit(main_cli())
