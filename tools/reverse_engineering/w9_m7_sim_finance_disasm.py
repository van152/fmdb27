#!/usr/bin/env python3
"""Extract static code evidence for contract, finance, board confidence and reputation paths."""
from __future__ import annotations
import argparse, hashlib, json, sqlite3, struct, sys
from pathlib import Path
import fm27_config as cfg
cfg.ensure_vendor()
import capstone, pefile
from capstone.x86 import X86_OP_IMM, X86_OP_MEM, X86_REG_RIP

OUT=cfg.SCRATCH_DIR/'w9_marathon'/'m7_sim_core_classes'/'out'
M5=cfg.SCRATCH_DIR/'w9_marathon'/'m5_full_rtti_vtable_atlas'/'out'/'v2701_rtti_vtables.sqlite'
O4=cfg.SCRATCH_DIR/'w8_deep_overnight'/'o4_plugin_v2701_rva_atlas'/'out'/'v2701_plugin_atlas.sqlite'
TERMS=('CONTRACT_MANAGER','FINANCE_MANAGER','BOARD','CONFIDENCE','REPUTATION','BUDGET','WAGE','SALARY','NEGOTIAT')
FOCUS=('CONTRACT_MANAGER','FINANCE_MANAGER','BOARD_CONFIDENCE_UPDATE_NEWS','STARTING_CONFIDENCE','STARTING_CONTRACT','CLUB_FINANCE','CLUB_REPUTATION','MANAGER_REPUTATION','CLUB_BUDGET','TRANSFER_BUDGET','WAGE_BUDGET','WEEKLY_WAGE','salary','wage','budget','board_confidence','confidence','reputation','contract','finance','negotiat','board request','transfer funds','club balance','income','expenditure')

def ro(p):
    if not p.is_file(): raise FileNotFoundError(p)
    c=sqlite3.connect('file:'+p.as_posix()+'?mode=ro',uri=True); c.row_factory=sqlite3.Row; return c

def run():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--selftest',action='store_true'); ap.add_argument('--max-functions',type=int,default=1600); a=ap.parse_args()
    if a.selftest:
        assert 'CONTRACT_MANAGER' in TERMS and 'FINANCE_MANAGER' in TERMS; print('selftest: OK'); return 0
    m=ro(M5); o=ro(O4); pe=pefile.PE(str(cfg.GAME_PLUGIN_DLL),fast_load=True); data=cfg.GAME_PLUGIN_DLL.read_bytes(); imagebase=int(pe.OPTIONAL_HEADER.ImageBase)
    def raw(rva):
        for s in pe.sections:
            if int(s.VirtualAddress)<=rva<int(s.VirtualAddress)+int(s.Misc_VirtualSize):
                n=int(s.PointerToRawData)+rva-int(s.VirtualAddress); return n if n<len(data) else None
        return None
    def secname(rva):
        for s in pe.sections:
            if int(s.VirtualAddress)<=rva<int(s.VirtualAddress)+max(int(s.Misc_VirtualSize),int(s.SizeOfRawData)):
                return s.Name.rstrip(b'\0').decode('ascii','replace')
        return None
    md=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64); md.detail=True
    classrows=[]; core_fns=set(); selected_types=[]
    for t in m.execute('select type_descriptor_rva,name from types'):
        name=t['name']; up=name.upper()
        if not any(k in up for k in TERMS): continue
        td=t['type_descriptor_rva']; vts=[dict(x) for x in m.execute('select * from vftables where type_descriptor_rva=?',(td,))]
        slots=[]
        for vt in vts: slots += [dict(x) for x in m.execute('select * from virtual_slots where vftable_rva=? order by slot',(vt['vftable_rva'],))]
        ctors=[dict(x) for x in m.execute('select * from class_constructors where type_descriptor_rva=? order by constructor_rva,lea_instruction_rva',(td,))]
        classrows.append({'name':name,'type_descriptor_rva':td,'vftables':vts,'virtual_slots':slots,'constructors':ctors})
        # Focus disassembly on principal manager vtables/singletons and domain state/action classes.
        core=any(x in up for x in ('CONTRACT_MANAGER','FINANCE_MANAGER','BOARD_TAKEOVER_MANAGER','BOARD_CONFIDENCE','STARTING_CONFIDENCE','CLUB_FINANCE','CLUB_REPUTATION','MANAGER_REPUTATION','CLUB_BUDGET','WAGE_BUDGET'))
        if core:
            selected_types.append(name); core_fns.update(s['function_rva'] for s in slots); core_fns.update(c['constructor_rva'] for c in ctors)
    focus={x.casefold() for x in FOCUS}; refs_by_fn={}
    for r in m.execute('select function_rva,insn_rva,text from function_string_refs'):
        text=r['text'] or ''
        if text.casefold() in focus:
            refs_by_fn.setdefault(r['function_rva'],[]).append({'insn_rva':r['insn_rva'],'text':text})
    seeds=set(core_fns)|set(refs_by_fn); funcs={r['begin_rva']:dict(r) for r in o.execute('select * from functions')}
    calls={}; allf=set(seeds)
    for f in sorted(seeds):
        out=[dict(x) for x in o.execute('select insn_rva,target_rva,fn_rva,target_fn,kind from calls where fn_rva=? order by insn_rva',(f,))]; calls[f]=out
        allf.update(x['target_fn'] for x in out if x['target_fn'] is not None)
    allf={f for f in allf if f in funcs}
    if len(allf)>a.max_functions: raise RuntimeError(f'{len(allf)} candidate functions exceeds --max-functions={a.max_functions}')
    details=[]
    for f in sorted(allf):
        fr=funcs[f]; sz=min(max(0,int(fr['size'] or 0)),0x1000); off=raw(f)
        if off is None or sz<=0 or off+sz>len(data): continue
        ins=list(md.disasm(data[off:off+sz],imagebase+f)); rows=[]; floats=[]; targets=[]
        for i in ins:
            r={'rva':i.address-imagebase,'bytes':i.bytes.hex(),'mnemonic':i.mnemonic,'op_str':i.op_str}
            for op in i.operands:
                if op.type==X86_OP_IMM and i.mnemonic.lower()=='call': targets.append(op.imm-imagebase if op.imm>=imagebase else op.imm)
                if op.type==X86_OP_MEM and op.mem.base==X86_REG_RIP:
                    dst=i.address+i.size+op.mem.disp-imagebase; r['rip_target_rva']=dst; r['target_section']=secname(dst)
                    mnem=i.mnemonic.lower(); width=8 if mnem.endswith('sd') else 4 if mnem.endswith('ss') else 0; p=raw(dst)
                    if width and p is not None and p+width<=len(data) and secname(dst) and secname(dst).lower().startswith(('.rdata','.data')):
                        v=struct.unpack('<d' if width==8 else '<f',data[p:p+width])[0]; r['float_constant']={'type':'f64' if width==8 else 'f32','value':v,'bytes':data[p:p+width].hex()}; floats.append({'rva':dst,**r['float_constant']})
                if op.type==X86_OP_MEM and op.mem.base==X86_REG_RIP:
                    dst=i.address+i.size+op.mem.disp-imagebase
                    if secname(dst) and secname(dst).lower().startswith('.rdata'):
                        p=raw(dst)
                        if p is not None:
                            sample=data[p:p+128]; z=sample.find(b'\0')
                            if z>0 and all(0x20<=b<0x7f for b in sample[:z]): r['rodata_ascii']=sample[:z].decode('ascii','replace')
            rows.append(r)
        strings=[dict(x) for x in m.execute('select insn_rva,string_rva,text from function_string_refs where function_rva=? order by insn_rva',(f,))]
        out=[dict(x) for x in o.execute('select insn_rva,target_rva,target_fn,kind from calls where fn_rva=? order by insn_rva',(f,))]
        incoming=[dict(x) for x in o.execute('select insn_rva,fn_rva,target_fn,kind from calls where target_fn=? order by fn_rva limit 30',(f,))]
        details.append({'function_rva':f,'end_rva':fr['end_rva'],'size':fr['size'],'selected_as':{'manager_or_domain_vtable_or_ctor':f in core_fns,'semantic_string_refs':refs_by_fn.get(f,[])},'instructions':rows,'direct_call_targets_rva':sorted(set(targets)),'o4_calls_out':out,'o4_calls_in':incoming,'m5_string_refs':strings,'float_constants':floats})
    marker_terms=('/GAME/CONTRACT','/GAME/FINANCE','/GAME/BOARD','/GAME/REPUTATION')
    markers=[]
    for r in o.execute('select rva,text,subsystems from strings'):
        text=r['text'] or ''; low=text.casefold()
        game_marker=text.startswith('/GAME/') and any(x in low for x in ('contract','finance','budget','wage','confidence','reputation'))
        domain_literal=len(text)<=256 and any(x in low for x in ('contract','budget','wage','confidence','reputation','club_finance','finance_manager')) and not any(x in low for x in ('tls','schannel','http','negotiate auth','renegotiation'))
        if any(x.casefold() in low for x in marker_terms) or game_marker or domain_literal:
            markers.append(dict(r))
    result={'binary':str(cfg.GAME_PLUGIN_DLL),'image_base':hex(imagebase),'sha256':hashlib.sha256(data).hexdigest(),'sources':{'m5':str(M5),'o4':str(O4)},'selection':{'type_name_terms':list(TERMS),'focus_strings':list(FOCUS),'matched_types':len(classrows),'core_types_used_for_function_selection':len(selected_types),'seed_functions':len(seeds),'disassembled_functions':len(details),'call_expansion':'one direct O4 call edge from seeds','per_function_disassembly_cap_bytes':4096},'classes':classrows,'core_selected_type_names':selected_types,'functions':details,'domain_marker_strings':markers,'evidence_status':{'contract_negotiation_chain':'not fully established; see exact function/call/string evidence','club_finance_budget_chain':'not fully established; see exact function/call/string evidence','board_confidence_chain':'not fully established; literal workflow markers are not proof of code path','reputation_change_chain':'not fully established; reputation RTTI/news labels are not proof of update arithmetic'},'limitations':['O4 call graph records direct-call edges; indirect calls and full CFG are not represented.','Linear disassembly is not decompilation; per-function body is capped at 0x1000 bytes and may be partial.','RIP-relative constants decoded from scalar SS/SD instructions only; other constants may be immediate, integer, indexed, or indirect.','RVA candidate association is based on RTTI constructors/vtables and exact M5 string refs; no runtime/IDA decompiler evidence was used.']}
    OUT.mkdir(parents=True,exist_ok=True); (OUT/'m7_sim_finance_disassembly.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    report=['# M7 第3轮：合同、财政、董事会信任与声望静态代码链','','- Binary: `game_plugin.dll` (read-only)','- SHA-256: `'+result['sha256']+'`',f"- 匹配类型：{len(classrows)}；核心类型构造/虚表函数：{len(core_fns)}；string-ref seeds：{len(refs_by_fn)}；callee 展开后函数：{len(details)}；解出的 SS/SD 常量：{sum(len(x['float_constants']) for x in details)}",'', '## 核心管理器 RTTI / 虚表 / 构造候选','']
    for c in classrows:
        if any(x in c['name'].upper() for x in ('CONTRACT_MANAGER','FINANCE_MANAGER','BOARD_TAKEOVER_MANAGER')):
            report.append(f"- `{c['name']}` TD `0x{c['type_descriptor_rva']:X}`；vftable `{', '.join('0x%X'%v['vftable_rva'] for v in c['vftables'])}`；slot function RVA `{', '.join('0x%X'%v['function_rva'] for v in c['virtual_slots'])}`；constructor candidate RVA `{', '.join('0x%X'%v['constructor_rva'] for v in c['constructors'])}`")
    report += ['', '## 当前证据状态','', '- 合同/薪资谈判：保留管理器、相关字符串、构造/虚函数与一跳直接 callees；未将字符串标签或 UI handler 误认为谈判算法。','- 俱乐部财政/预算：同上；需要从证据函数确认读写字段、算术和限制分支后才能给预算伪代码。','- 董事会信任：confidence/board 类型与流程标记可定位，但未证明信任更新公式或阈值。','- 声望变动：reputation 类型/新闻标签可定位，但未证明更新触发、增量或常量表。','', '## 可复核候选流程字符串','']
    key_names={'budget_change','audit_feature_confidence','allow_board_confidence','wage_budget_turnover','contract_durations_players_effected_wage','wage_cap','wage_rules','wage_rules_wage_type','wage_rules_division_level','wage_rules_above_age','wage_rules_below_age','max_wage_rules','num_max_wage_exempt_players','exempt_max_wage','max_wage_rules_apply_to_relegated_teams','max_wage_for_salary_cap','allowed_yearly_wage_rise','yearly_wage_rise_threshold','non_foreign_player_wage_cap_percentage','STARTING_CONFIDENCE','STARTING_WEEKLY_WAGE_CONTRIBUTION','FAILED_CONTRACT_NEGOTIATION_INFO','RELEASED_PLAYER_WAGES','TRANSFER_CONFIDENCE','negotiationstage','clubvisionnegotiationtype','is_weekly_wage','is_ige_wage'}
    for r in markers:
        text=r['text'] or ''
        if text.startswith('/GAME/') or text in key_names:
            report.append(f"- `0x{r['rva']:X}` `{text}`")
    report += ['', '详细的逐条 RVA、指令字节、直接调用、incoming/outgoing O4 边、M5 string refs 与浮点常量记录见 `m7_sim_finance_disassembly.json`。当前反汇编是线性静态证据，未充分建立链路数据流，故不输出貌似精确但无证据支持的行为伪代码。','', '## 限制','', '只读读取目标 DLL；未启动或挂接游戏/编辑器。O4 直接调用图不覆盖间接调用/完整 CFG；函数体最多反汇编前 0x1000 字节。']
    (OUT/'M7_R3_REPORT.md').write_text('\n'.join(report)+'\n',encoding='utf-8'); (OUT/'M7_R3_DONE.md').write_text('M7 第3轮静态证据提取完成。尚未证明薪资谈判、预算、董事会信任或声望更新算法；请以 JSON 中 RVA/字节/call edges 为后续分析依据。\n',encoding='utf-8')
    print(json.dumps(result['selection'],ensure_ascii=False)); return 0
if __name__=='__main__':
    try: raise SystemExit(run())
    except Exception as e: print(f'FATAL: {e}',file=sys.stderr); raise SystemExit(2)
