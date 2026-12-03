#!/usr/bin/env python3
"""Cross-link M5 RTTI atlas with O4 function/string/reference/call database."""
from __future__ import annotations
import argparse, json, sqlite3, struct, sys
from pathlib import Path
import fm27_config as cfg
cfg.ensure_vendor()
from capstone import Cs, CS_ARCH_X86, CS_MODE_64
from capstone.x86_const import X86_OP_IMM, X86_OP_MEM, X86_REG_RIP

OUT=cfg.SCRATCH_DIR/'w9_marathon'/'m5_full_rtti_vtable_atlas'/'out'
RTTI=OUT/'v2701_rtti_vtables.sqlite'
O4=cfg.SCRATCH_DIR/'w8_deep_overnight'/'o4_plugin_v2701_rva_atlas'/'out'/'v2701_plugin_atlas.sqlite'

def main():
    if not RTTI.exists() or not O4.exists(): raise FileNotFoundError('M5/O4 database missing')
    c=sqlite3.connect(RTTI); o=sqlite3.connect(f'file:{O4.as_posix()}?mode=ro',uri=True)
    funcs=o.execute('select begin_rva,end_rva from functions').fetchall(); refs=o.execute('select insn_rva,target_rva,fn_rva,kind,target_text from refs').fetchall()
    strings={r[0]:r[1] for r in o.execute('select rva,text from strings')}
    calls=o.execute('select insn_rva,target_rva,fn_rva,target_fn,kind from calls').fetchall()
    vtables={r[0]:r[1:] for r in c.execute('select vftable_rva,col_rva,type_descriptor_rva,type_name,object_offset,slot_count from vftables')}
    starts={b for b,e in funcs}; fn_end={b:e for b,e in funcs}
    c.executescript('''DROP TABLE IF EXISTS function_string_refs; DROP TABLE IF EXISTS function_external_calls; DROP TABLE IF EXISTS virtual_function_links; DROP TABLE IF EXISTS class_constructors; DROP TABLE IF EXISTS constructor_size_candidates; DROP TABLE IF EXISTS cross_analysis_metadata;
    CREATE TABLE function_string_refs(function_rva INTEGER,insn_rva INTEGER,string_rva INTEGER,text TEXT,PRIMARY KEY(function_rva,insn_rva,string_rva));
    CREATE TABLE function_external_calls(function_rva INTEGER,insn_rva INTEGER,target_rva INTEGER,target_fn INTEGER,kind TEXT,PRIMARY KEY(function_rva,insn_rva,target_rva));
    CREATE TABLE virtual_function_links(type_descriptor_rva INTEGER,type_name TEXT,vftable_rva INTEGER,slot INTEGER,function_rva INTEGER,strings_json TEXT,calls_json TEXT,PRIMARY KEY(vftable_rva,slot));
    CREATE TABLE class_constructors(type_descriptor_rva INTEGER,type_name TEXT,vftable_rva INTEGER,constructor_rva INTEGER,lea_instruction_rva INTEGER,object_offset INTEGER,evidence TEXT,PRIMARY KEY(vftable_rva,constructor_rva,lea_instruction_rva));
    CREATE TABLE constructor_size_candidates(type_descriptor_rva INTEGER,type_name TEXT,constructor_rva INTEGER,allocation_call_rva INTEGER,size_bytes INTEGER,argument_register TEXT,evidence TEXT,confidence TEXT);
    CREATE TABLE cross_analysis_metadata(key TEXT PRIMARY KEY,value TEXT);
    CREATE INDEX fsr_fn ON function_string_refs(function_rva); CREATE INDEX fsc_fn ON function_external_calls(function_rva); CREATE INDEX vfl_type ON virtual_function_links(type_descriptor_rva); CREATE INDEX cc_type ON class_constructors(type_descriptor_rva); CREATE INDEX cc_ctor ON class_constructors(constructor_rva);''')
    # Preserve direct database joins from O4; refs with a string target are the primary string associations.
    sr_by_fn={}
    for ins,tgt,fn,kind,txt in refs:
        text=txt or strings.get(tgt)
        if text is not None:
            c.execute('INSERT OR IGNORE INTO function_string_refs VALUES (?,?,?,?)',(fn,ins,tgt,text)); sr_by_fn.setdefault(fn,[]).append({'rva':tgt,'text':text,'insn_rva':ins})
    ext_by_fn={}
    for ins,tgt,fn,tfn,kind in calls:
        if tfn is None:
            c.execute('INSERT OR IGNORE INTO function_external_calls VALUES (?,?,?,?,?)',(fn,ins,tgt,tfn,kind)); ext_by_fn.setdefault(fn,[]).append({'target_rva':tgt,'insn_rva':ins,'kind':kind})
    # Identify constructor xrefs by decoding containing exception-described function and requiring LEA RIP->vftable.
    import pefile
    dll=cfg.GAME_PLUGIN_DLL; raw=dll.read_bytes(); pe=pefile.PE(data=raw,fast_load=True); base=int(pe.OPTIONAL_HEADER.ImageBase)
    def read_rva(rva,n):
        try: off=pe.get_offset_from_rva(rva)
        except Exception: return b''
        return raw[off:off+n]
    md=Cs(CS_ARCH_X86,CS_MODE_64); md.detail=True
    ctors_by_cls={}; ctor_sizes=[]; decode_errors=0; lea_refs=0
    vtables_at={vt:(col,td,name,obj) for vt,(col,td,name,obj,count) in vtables.items()}
    # O4 refs narrows candidate functions, but disassembly confirms exact LEA destination.
    candidate_fn={fn for _,target,fn,_,_ in refs if target in vtables_at}
    for fn in sorted(candidate_fn):
        end=fn_end.get(fn)
        if end is None or end-fn>0x40000: continue
        try: off=pe.get_offset_from_rva(fn)
        except Exception: decode_errors+=1; continue
        insns=list(md.disasm(raw[off:off+(end-fn)],base+fn))
        for i,ins in enumerate(insns):
            if ins.mnemonic!='lea': continue
            dest=None
            for op in ins.operands:
                if op.type==X86_OP_MEM and op.mem.base==X86_REG_RIP: dest=ins.address+ins.size+op.mem.disp-base
            if dest not in vtables_at: continue
            lea_refs+=1; col,td,name,obj=vtables_at[dest]
            ev=f'LEA RIP-relative exact destination vftable RVA 0x{dest:X}; instruction RVA 0x{ins.address-base:X}'
            c.execute('INSERT OR IGNORE INTO class_constructors VALUES (?,?,?,?,?,?,?)',(td,name,dest,fn,ins.address-base,obj,ev))
            ctors_by_cls.setdefault((td,name),set()).add(fn)
            # Weak candidate: immediate in RCX/ECX assignment immediately preceding direct call.
            # This is explicitly heuristic; no interprocedural register/dataflow proof is claimed.
            for j in range(max(0,i-8),min(len(insns),i+8)):
                call=insns[j]
                if call.mnemonic!='call' or not call.operands or call.operands[0].type!=X86_OP_IMM: continue
                target=int(call.operands[0].imm)-base
                if target in starts: continue
                preceding=insns[max(0,j-4):j]
                for a in preceding:
                    if a.mnemonic not in ('mov','movabs') or len(a.operands)!=2 or a.operands[1].type!=X86_OP_IMM: continue
                    reg=a.reg_name(a.operands[0].reg) if a.operands[0].type==1 else ''
                    if reg not in ('ecx','rcx'): continue
                    size=int(a.operands[1].imm)
                    if 0<size<=0x100000:
                        evidence=f'constructor 0x{fn:X}: {a.mnemonic} {reg}, 0x{size:X} at RVA 0x{a.address-base:X}; direct call 0x{target:X} at RVA 0x{call.address-base:X}; arg/register dataflow unverified'
                        ctor_sizes.append((td,name,fn,call.address-base,size,reg,evidence,'low_heuristic'))
    c.executemany('INSERT INTO constructor_size_candidates VALUES (?,?,?,?,?,?,?,?)',ctor_sizes)
    # Virtual function links expose function-level string/call evidence for every slot.
    for vt,(col,td,name,obj,count) in vtables.items():
        for slot,fn,valid in c.execute('select slot,function_rva,exception_directory_hit from virtual_slots where vftable_rva=?',(vt,)).fetchall():
            ss=sr_by_fn.get(fn,[]); cc=ext_by_fn.get(fn,[])
            c.execute('INSERT OR REPLACE INTO virtual_function_links VALUES (?,?,?,?,?,?,?)',(td,name,vt,slot,fn,json.dumps(ss,ensure_ascii=False),json.dumps(cc,ensure_ascii=False)))
    meta={'o4_database':str(O4),'rtti_database':str(RTTI),'o4_functions':len(funcs),'o4_rip_refs':len(refs),'o4_calls':len(calls),'string_reference_rows':c.execute('select count(*) from function_string_refs').fetchone()[0],'external_call_rows':c.execute('select count(*) from function_external_calls').fetchone()[0],'constructor_vftable_lea_sites':lea_refs,'constructor_class_links':c.execute('select count(*) from class_constructors').fetchone()[0],'size_candidates':len(ctor_sizes),'size_inference_note':'Only low-confidence immediate-to-RCX/ECX near a direct out-of-function call is stored as allocation-size candidate. The O4 call table lacks indirect call resolution; size is not asserted as class size without argument/dataflow proof.'}
    c.executemany('INSERT INTO cross_analysis_metadata VALUES (?,?)',[(k,json.dumps(v)) for k,v in meta.items()]); c.commit(); c.close(); o.close()
    (OUT/'cross_atlas_summary.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    with (OUT/'REPORT.md').open('a',encoding='utf-8') as f: f.write('\n## O4 cross-atlas joins\n\n'+'\n'.join(f'- **{k}:** `{v}`' for k,v in meta.items())+'\n')
    print(json.dumps(meta,indent=2)); return 0

def cli():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--build',action='store_true'); p.add_argument('--selftest',action='store_true'); a=p.parse_args()
    if a.selftest:
        c=sqlite3.connect(RTTI); n=c.execute('select count(*) from virtual_function_links').fetchone()[0]; bad=c.execute('select count(*) from virtual_slots where exception_directory_hit<>1').fetchone()[0]; c.close(); print(f'virtual_function_links={n} invalid_slots={bad}'); return 0 if n and not bad else 1
    return main()
if __name__=='__main__':
    try: sys.exit(cli())
    except Exception as e: print(f'ERROR: {e}',file=sys.stderr); sys.exit(2)
