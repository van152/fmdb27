#!/usr/bin/env python3
"""Static disassembly evidence extraction for injury, condition, fitness and morale managers."""
from __future__ import annotations
import argparse, hashlib, json, sqlite3, struct, sys
from pathlib import Path
import fm27_config as cfg
cfg.ensure_vendor()
import capstone, pefile
from capstone.x86 import X86_OP_IMM, X86_OP_MEM, X86_REG_RIP

TASK=cfg.SCRATCH_DIR/'w9_marathon'/'m7_sim_core_classes'/'out'
M5=cfg.SCRATCH_DIR/'w9_marathon'/'m5_full_rtti_vtable_atlas'/'out'/'v2701_rtti_vtables.sqlite'
O4=cfg.SCRATCH_DIR/'w8_deep_overnight'/'o4_plugin_v2701_rva_atlas'/'out'/'v2701_plugin_atlas.sqlite'
KEYS=('INJURY_MANAGER','PITCH_CONDITION_MANAGER','MORALE_MANAGER','FITNESS','CONDITION','INJURY','MORALE','HAPPINESS')
FOCUS=('injury_location_id','injury_severity_id','reoccurring_injury','player_injury_susceptibility_id','INJURY_HISTORY','PLAYER_INJURY','FINISHED_MATCH_CONDITION','remove_injuries','club_morale','scale_by_team_morale','TSF_MATCH_FITNESS','TSF_BOOST_LOW_MATCH_FITNESS','TSF_MORALE','TSF_CONDITION','TSF_UNHAPPINESS','Natural Fitness','Coaching Fitness')

def connect(p):
    if not p.is_file(): raise FileNotFoundError(p)
    c=sqlite3.connect('file:'+p.as_posix()+'?mode=ro',uri=True); c.row_factory=sqlite3.Row; return c

def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--selftest',action='store_true'); ap.add_argument('--max-functions',type=int,default=2000); a=ap.parse_args()
    if a.selftest:
        assert len(KEYS)==8 and len(FOCUS)>=10; print('selftest: OK'); return 0
    m=connect(M5); o=connect(O4)
    pe=pefile.PE(str(cfg.GAME_PLUGIN_DLL),fast_load=True); blob=cfg.GAME_PLUGIN_DLL.read_bytes(); base=int(pe.OPTIONAL_HEADER.ImageBase)
    def raw(rva):
        for s in pe.sections:
            if int(s.VirtualAddress)<=rva<int(s.VirtualAddress)+int(s.Misc_VirtualSize):
                off=int(s.PointerToRawData)+rva-int(s.VirtualAddress)
                return off if off<len(blob) else None
        return None
    def section(rva):
        for s in pe.sections:
            if int(s.VirtualAddress)<=rva<int(s.VirtualAddress)+max(int(s.Misc_VirtualSize),int(s.SizeOfRawData)):
                return s.Name.rstrip(b'\0').decode('ascii','replace')
        return None
    md=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64); md.detail=True; md.skipdata=False
    classes=[]; class_functions=set()
    types=m.execute('select type_descriptor_rva,name from types').fetchall()
    for t in types:
        name=t['name']
        if not any(k in name.upper() for k in KEYS): continue
        td=t['type_descriptor_rva']
        vts=[dict(x) for x in m.execute('select * from vftables where type_descriptor_rva=?',(td,))]
        slots=[]
        for vt in vts:
            ss=[dict(x) for x in m.execute('select * from virtual_slots where vftable_rva=? order by slot',(vt['vftable_rva'],))]; slots+=ss
        ctors=[dict(x) for x in m.execute('select * from class_constructors where type_descriptor_rva=? order by constructor_rva,lea_instruction_rva',(td,))]
        classes.append({'name':name,'type_descriptor_rva':td,'vftables':vts,'virtual_slots':slots,'constructors':ctors})
        if any(k in name.upper() for k in ('INJURY_MANAGER','MORALE_MANAGER','PITCH_CONDITION_MANAGER','PLAYER_INJURY','FINISHED_MATCH_CONDITION')):
            class_functions.update(x['function_rva'] for x in slots); class_functions.update(x['constructor_rva'] for x in ctors)
    # Select evidence-bearing functions by exact strings/constants from M5's instruction-string reference corpus.
    chosen={}
    focus_exact={k.casefold() for k in FOCUS}
    for r in m.execute('select function_rva,insn_rva,text from function_string_refs'):
        tx=r['text'] or ''
        if tx.casefold() in focus_exact:
            chosen.setdefault(r['function_rva'],[]).append({'insn_rva':r['insn_rva'],'text':tx})
    seeds=set(class_functions)|set(chosen)
    frows={r['begin_rva']:dict(r) for r in o.execute('select * from functions')}
    # add one direct call edge layer, preserving exact O4 CALL destinations
    calls_by_fn={}; allf=set(seeds)
    for f in sorted(seeds):
        calls=[dict(r) for r in o.execute('select insn_rva,target_rva,fn_rva,target_fn,kind from calls where fn_rva=? order by insn_rva',(f,))]
        calls_by_fn[f]=calls
        allf.update(r['target_fn'] for r in calls if r['target_fn'] is not None)
    allf={f for f in allf if f in frows}
    if len(allf)>a.max_functions: raise RuntimeError(f'{len(allf)} candidate functions exceeds --max-functions={a.max_functions}')
    details=[]
    for f in sorted(allf):
        fr=frows[f]; size=min(max(0,int(fr['size'] or 0)),0x1000); off=raw(f)
        if not off or size<=0 or off+size>len(blob): continue
        ins=list(md.disasm(blob[off:off+size],base+f)); out=[]; direct=[]; constants=[]
        for i in ins:
            row={'rva':i.address-base,'bytes':i.bytes.hex(),'mnemonic':i.mnemonic,'op_str':i.op_str}
            if i.mnemonic == 'data':
                out.append(row); continue
            for op in i.operands:
                if op.type==X86_OP_IMM and i.mnemonic.lower()=='call': direct.append(op.imm-base if op.imm>=base else op.imm)
                if op.type==X86_OP_MEM and op.mem.base==X86_REG_RIP:
                    dst=i.address+i.size+op.mem.disp-base; sec=section(dst); row['rip_target_rva']=dst; row['rip_target_section']=sec
                    width=8 if i.mnemonic.lower().endswith('sd') else 4 if i.mnemonic.lower().endswith('ss') else 0
                    q=raw(dst)
                    if width and q is not None and q+width<=len(blob) and sec and sec.lower().startswith(('.rdata','.data')):
                        val=struct.unpack('<d' if width==8 else '<f',blob[q:q+width])[0]
                        row['scalar_constant']={'type':'f64' if width==8 else 'f32','value':val,'bytes':blob[q:q+width].hex()}; constants.append({'rva':dst,**row['scalar_constant']})
            out.append(row)
        fstrings=[dict(r) for r in m.execute('select insn_rva,string_rva,text from function_string_refs where function_rva=? order by insn_rva',(f,))]
        outgoing=[dict(r) for r in o.execute('select insn_rva,target_rva,target_fn,kind from calls where fn_rva=? order by insn_rva',(f,))]
        incoming=[dict(r) for r in o.execute('select insn_rva,fn_rva,target_fn,kind from calls where target_fn=? order by fn_rva limit 25',(f,))]
        details.append({'function_rva':f,'end_rva':fr['end_rva'],'size':fr['size'],'candidate_roles':{'manager_vtable_or_ctor':f in class_functions,'string_evidence':chosen.get(f,[])},'instructions':out,'direct_call_targets_rva':sorted(set(direct)),'o4_calls_out':outgoing,'o4_calls_in':incoming,'m5_string_refs':fstrings,'referenced_float_constants':constants})
    # strings corpus: manager-labelled pipeline markers and static configuration literals
    strings=[dict(r) for r in o.execute('select rva,text,subsystems from strings') if any(k.casefold() in (r['text'] or '').casefold() for k in ('/GAME/INJURIES/','/GAME/MORALE/','injury_severity','player_injury_susceptibility','reoccurring_injury','finished_match_condition','club_morale','fitness'))]
    result={'binary':str(cfg.GAME_PLUGIN_DLL),'image_base':hex(base),'dll_sha256':hashlib.sha256(blob).hexdigest(),'sources':{'m5':str(M5),'o4':str(O4)},'selection':{'class_name_terms':list(KEYS),'string_focus_terms':list(FOCUS),'seed_functions':len(seeds),'disassembled_functions':len(details),'call_expansion':'one direct O4 call edge from candidate seeds'},'classes':classes,'candidate_functions':details,'pipeline_and_config_strings':strings,'conclusions':{'injury_trigger':'unknown / not proven from this evidence set','recovery_days':'unknown / no numeric recovery-duration branch established','fitness_update':'unknown / no proven player-condition update routine established','morale_update':'unknown / morale-related class and labels exist, but update arithmetic/dataflow not yet proven'},'limitations':['M5 and O4 are static atlas artifacts; O4 call edges are direct-call atlas edges, not a complete CFG or call graph for indirect calls.','Disassembly is linear, not a decompiler; function bodies in JSON are capped at the first 0x1000 bytes, so longer routines are partial. Instruction-to-pseudocode labels must not be interpreted as proven semantics.','A scalar is reported only when an SS/SD instruction references a mapped .rdata/.data target. Absence does not prove no constants or immediates are used.','No runtime execution, process attachment, or external-file writes were performed.']}
    TASK.mkdir(parents=True,exist_ok=True); (TASK/'m7_sim_core_disassembly.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    report=['# M7 第2轮：INJURY / CONDITION / FITNESS / MORALE 静态反汇编证据','','- Binary: `game_plugin.dll` (read-only)','- SHA-256: `'+result['dll_sha256']+'`',f"- 命中类：{len(classes)}；候选 seed 函数：{len(seeds)}；展开并反汇编函数：{len(details)}；已捕获浮点常量引用：{sum(len(x['referenced_float_constants']) for x in details)}",'', '## 核心实体','']
    for c in classes:
        if any(z in c['name'].upper() for z in ('INJURY_MANAGER','PITCH_CONDITION_MANAGER','MORALE_MANAGER')):
            vt_text=', '.join('0x%X'%x['vftable_rva'] for x in c['vftables'])
            slot_text=', '.join('0x%X'%x['function_rva'] for x in c['virtual_slots'])
            ctor_text=', '.join('0x%X'%x['constructor_rva'] for x in c['constructors'])
            report.append(f"- `{c['name']}` TD `0x{c['type_descriptor_rva']:X}`；vftable `{vt_text}`；slots `{slot_text}`；constructor candidate RVA `{ctor_text}`")
    report += ['', '## 当前代码级结论','', '- 伤病触发条件：**unknown / 未证实**。','- 伤病恢复天数：**unknown / 未找到能证明恢复日数计算的控制流与数据流**。','- 体能与士气更新算式：**unknown / 类名、配置键和流程标签仅表明领域关联，不等于更新算法**。','- M5 识别到的 `INJURY_MANAGER` / `MORALE_MANAGER` 虚表槽很少，且其中可能是析构/生命周期槽；不能把它们等同于主要模拟逻辑。','', '## 伪代码状态','', '目前不能负责任地给出伤病触发、恢复天数或士气/体能数值更新的行为伪代码。将线性反汇编机械转成算法会超出证据。JSON 保留所选函数完整指令、精确 RVA、直接调用、incoming/outgoing O4 边、M5 字符串引用及可识别的浮点常量引用，供下一步按候选数据流判读。', '', '## 重要候选标签','']
    for r in strings:
        if (r['text'] or '').startswith('/GAME/') or any(k in (r['text'] or '').casefold() for k in ('injury_severity','player_injury_susceptibility','reoccurring_injury','finished_match_condition','club_morale')):
            report.append(f"- `0x{r['rva']:X}` `{r['text']}`")
    report += ['', '## 方法与限制','', '只读读取游戏 DLL；用 M5 RTTI、vtable、constructor、function_string_refs 与 O4 calls/strings 选取函数，再用 Capstone 线性反汇编；没有启动或挂接游戏/编辑器，也没有向外部目录写入。线性指令不构成完整 CFG；间接调用与函数指针可能漏失。详见 JSON 的 limitations。']
    (TASK/'M7_R2_REPORT.md').write_text('\n'.join(report)+'\n',encoding='utf-8')
    (TASK/'M7_R2_DONE.md').write_text('M7 第2轮只读静态证据提取完成；伤病触发/恢复天数/体能士气更新算法均保持 unknown，未以猜测补全。详见 M7_R2_REPORT.md 与 m7_sim_core_disassembly.json。\n',encoding='utf-8')
    print(json.dumps(result['selection'],ensure_ascii=False)); return 0
if __name__=='__main__':
    try: raise SystemExit(main())
    except Exception as e: print(f'FATAL: {e}',file=sys.stderr); raise SystemExit(2)
