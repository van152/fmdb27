#!/usr/bin/env python3
"""Trace PLAYER/PERSON runtime RTTI and construction evidence against O1's verified 69-byte row block."""
from __future__ import annotations
import argparse, hashlib, json, sqlite3, struct, sys
from pathlib import Path
import fm27_config as cfg
cfg.ensure_vendor()
import capstone, pefile
from capstone.x86 import X86_OP_IMM, X86_OP_MEM

OUT=cfg.SCRATCH_DIR/'w9_marathon'/'m7_sim_core_classes'/'out'
M5=cfg.SCRATCH_DIR/'w9_marathon'/'m5_full_rtti_vtable_atlas'/'out'/'v2701_rtti_vtables.sqlite'
O4=cfg.SCRATCH_DIR/'w8_deep_overnight'/'o4_plugin_v2701_rva_atlas'/'out'/'v2701_plugin_atlas.sqlite'
O1=cfg.SCRATCH_DIR/'w8_deep_overnight'/'o1_full_sqlite_warehouse'/'out'/'fm27_warehouse.sqlite'
O1_META=cfg.SCRATCH_DIR/'w8_deep_overnight'/'o1_full_sqlite_warehouse'/'out'/'player_attribute_validation.json'
EXACT={'.?AVPERSON@db@@','.?AVPLAYER@db@@','.?AVBASIC_PERSON@db@@','.?AVACTUAL_PERSON@db@@','.?AVACTUAL_PLAYER@db@@','.?AVVIRTUAL_PLAYER@db@@','.?AVACTUAL_PLAYER_AND_NON_PLAYER@db@@','.?AVHUMAN_NON_PLAYER@db@@','.?AVACTUAL_NON_PLAYER@db@@','.?AVACTUAL_PERSON_BASE@db@@'}

def ro(path):
    if not path.is_file(): raise FileNotFoundError(path)
    c=sqlite3.connect('file:'+path.as_posix()+'?mode=ro',uri=True); c.row_factory=sqlite3.Row; return c

def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--selftest',action='store_true'); ap.add_argument('--max-functions',type=int,default=1200); a=ap.parse_args()
    if a.selftest:
        assert len(EXACT)>=8 and O1.is_file() and M5.is_file(); print('selftest: OK'); return 0
    m=ro(M5); o=ro(O4); d=ro(O1); pe=pefile.PE(str(cfg.GAME_PLUGIN_DLL),fast_load=True); blob=cfg.GAME_PLUGIN_DLL.read_bytes(); base=int(pe.OPTIONAL_HEADER.ImageBase)
    def raw(rva):
        for s in pe.sections:
            if int(s.VirtualAddress)<=rva<int(s.VirtualAddress)+int(s.Misc_VirtualSize):
                n=int(s.PointerToRawData)+rva-int(s.VirtualAddress); return n if n<len(blob) else None
        return None
    def sec(rva):
        for s in pe.sections:
            if int(s.VirtualAddress)<=rva<int(s.VirtualAddress)+max(int(s.Misc_VirtualSize),int(s.SizeOfRawData)):
                return s.Name.rstrip(b'\0').decode('ascii','replace')
        return None
    md=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64); md.detail=True
    selected=[]; seeds=set(); selected_names=[]
    for t in m.execute('select type_descriptor_rva,name from types order by name'):
        if t['name'] not in EXACT: continue
        td=t['type_descriptor_rva']; vts=[dict(x) for x in m.execute('select * from vftables where type_descriptor_rva=? order by object_offset,vftable_rva',(td,))]
        slots=[]
        for v in vts: slots += [dict(x) for x in m.execute('select * from virtual_slots where vftable_rva=? order by slot',(v['vftable_rva'],))]
        locs=[dict(x) for x in m.execute('select * from locators where type_descriptor_rva=?',(td,))]
        bases=[]
        for loc in locs:
            bases += [dict(x) for x in m.execute('select ordinal,type_name,contained_bases,mdisp,pdisp,vdisp,attributes from bases where col_rva=? order by ordinal',(loc['col_rva'],)) if x['type_name']!=t['name']]
        ctors=[dict(x) for x in m.execute('select * from class_constructors where type_descriptor_rva=? order by constructor_rva,lea_instruction_rva',(td,))]
        sizes=[dict(x) for x in m.execute('select * from constructor_size_candidates where type_descriptor_rva=? order by constructor_rva',(td,))]
        selected.append({'name':t['name'],'td_rva':td,'locators':locs,'rtti_base_entries_excluding_self':bases,'vftables':vts,'virtual_slots':slots,'constructor_candidates':ctors,'size_candidates':sizes})
        selected_names.append(t['name'])
        seeds.update(x['constructor_rva'] for x in ctors); seeds.update(x['function_rva'] for x in slots)
    funcs={r['begin_rva']:dict(r) for r in o.execute('select * from functions')}; allf=set(seeds); calls={}
    for f in sorted(seeds):
        out=[dict(x) for x in o.execute('select insn_rva,target_rva,target_fn,kind from calls where fn_rva=? order by insn_rva',(f,))]; calls[f]=out
        allf.update(x['target_fn'] for x in out if x['target_fn'] is not None)
    allf={x for x in allf if x in funcs}
    if len(allf)>a.max_functions: raise RuntimeError(f'{len(allf)} functions exceeds cap {a.max_functions}')
    detail=[]
    for f in sorted(allf):
        fr=funcs[f]; size=min(max(0,int(fr['size'] or 0)),0x1800); pos=raw(f)
        if pos is None or size<=0 or pos+size>len(blob): continue
        ins=list(md.disasm(blob[pos:pos+size],base+f)); rows=[]; accesses=[]; vdispatch=[]; riprefs=[]
        for i in ins:
            row={'rva':i.address-base,'bytes':i.bytes.hex(),'mnemonic':i.mnemonic,'op_str':i.op_str}
            for op in i.operands:
                if op.type==X86_OP_MEM:
                    mem={'base':i.reg_name(op.mem.base) if op.mem.base else None,'index':i.reg_name(op.mem.index) if op.mem.index else None,'scale':op.mem.scale,'disp':op.mem.disp,'width_bytes':op.size}
                    if op.mem.base==capstone.x86_const.X86_REG_RIP:
                        target=i.address+i.size+op.mem.disp-base; mem['target_rva']=target; mem['target_section']=sec(target); riprefs.append({'instruction_rva':i.address-base,**mem})
                    # Common MS x64 this-pointer bases; this is an observed displacement, not a proven C++ field name.
                    if i.reg_name(op.mem.base) in ('rcx','rdx','rdi','rsi','rbx','rax') and op.mem.base!=capstone.x86_const.X86_REG_RIP:
                        accesses.append({'instruction_rva':i.address-base,'mnemonic':i.mnemonic,'operand':i.op_str,**mem})
                    if i.mnemonic.lower()=='call' and op.mem.disp>=0:
                        vdispatch.append({'instruction_rva':i.address-base,'mnemonic':i.mnemonic,'operand':i.op_str,'base_register':i.reg_name(op.mem.base),'slot_byte_displacement':op.mem.disp,'slot_index_if_vptr_base':op.mem.disp//8 if op.mem.disp%8==0 else None})
            rows.append(row)
        outgoing=[dict(x) for x in o.execute('select insn_rva,target_rva,target_fn,kind from calls where fn_rva=? order by insn_rva',(f,))]
        incoming=[dict(x) for x in o.execute('select insn_rva,fn_rva,target_fn,kind from calls where target_fn=? order by fn_rva limit 30',(f,))]
        strings=[dict(x) for x in m.execute('select insn_rva,string_rva,text from function_string_refs where function_rva=? order by insn_rva',(f,))]
        detail.append({'function_rva':f,'end_rva':fr['end_rva'],'size':fr['size'],'is_seed_ctor_or_vslot':f in seeds,'instructions':rows,'observed_memory_displacements':accesses,'possible_indirect_virtual_calls':vdispatch,'rip_references':riprefs,'direct_calls_out':outgoing,'direct_calls_in_sample':incoming,'function_string_refs':strings})
    cols=[r['name'] for r in d.execute('pragma table_info(player_attributes)')]
    positions=['GK','SW','DL','DC','DR','DM','ML','MC','MR','AML','AMC','AMR','ST','WBL','WBR']; attrs=[x for x in cols if x.startswith('PD')]
    if len(positions)!=15 or len(attrs)!=54: raise ValueError(f'O1 schema shape mismatch: {len(positions)} positions / {len(attrs)} PD fields')
    disk_fields=[{'block_byte_offset':i,'column':name,'record_body_offset':30+i,'block_group':'position' if i<15 else 'player_attribute'} for i,name in enumerate(positions+attrs)]
    db_summary={'integrity_check':d.execute('pragma integrity_check').fetchone()[0],'player_attributes_rows':d.execute('select count(*) from player_attributes').fetchone()[0],'distinct_uid':d.execute('select count(distinct uid) from player_attributes').fetchone()[0],'columns':cols,'verified_69B_layout':{'source_record_body_slice':'body[30:99]','block_bytes':69,'position_bytes':15,'PD_bytes':54,'mapping':disk_fields,'validation_artifact':str(O1_META)}}
    sample=json.loads(O1_META.read_text(encoding='utf-8')) if O1_META.is_file() else None
    result={'binary':str(cfg.GAME_PLUGIN_DLL),'sha256':hashlib.sha256(blob).hexdigest(),'image_base':hex(base),'sources':{'M5':str(M5),'O4':str(O4),'O1':str(O1)},'selection':{'exact_class_names':selected_names,'seed_constructors_and_vslots':len(seeds),'disassembled_seed_plus_one_hop_functions':len(detail),'call_expansion':'one direct O4 callee edge; indirect edges are not represented','per_function_byte_cap':0x1800},'runtime_classes':selected,'runtime_functions':detail,'o1_database_evidence':db_summary,'o1_five_player_native_validation':sample,'mapping_conclusion':{'disk_to_db_layer':'L1/L3 closure in O1: player record body[30:99] equals exactly 15 position bytes + 54 PD bytes; five sample records match editor.exe native 69B reads at caller VA 0x140D50E25.','db_bytes_to_game_plugin_runtime_offsets':'unknown / not proven. M5 yields RTTI subobject offsets and observed instructions, but no demonstrated field-by-field load/store bridge from O1 69B byte index to game_plugin.dll object offsets in this pass.','layout_note':'M5 vftable object_offset and constructor LEA object_offset establish subobject/vptr placement where listed; they do not by themselves establish complete object size or data-member names.'},'limitations':['RIP-relative disassembly uses game_plugin.dll only; O1 native reader evidence is editor.exe at VA 0x140D50E25, a different binary and ABI context.','Memory displacements are raw operand evidence; register identity alone does not prove that a base register is this.','Constructor/vtable atlas is conservative and can omit non-RTTI, secondary, thunk, or non-exception-directory functions.','One-hop O4 direct-call expansion misses indirect virtual dispatch targets.']}
    OUT.mkdir(parents=True,exist_ok=True); (OUT/'m7_sim_player_runtime_layout.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    report=['# M7 第4轮：PLAYER / PERSON / ATTRIBUTE 运行期布局与 O1 69B 映射','','- Binary: `game_plugin.dll` (read-only)','- SHA-256: `'+result['sha256']+'`',f"- RTTI 精确类：{len(selected)}；构造/虚表 seed：{len(seeds)}；一跳函数反汇编：{len(detail)}",'', '## O1 已验证磁盘块','', '- `player_attributes` SQLite integrity=`'+db_summary['integrity_check']+'`；行数='+str(db_summary['player_attributes_rows'])+'；uid distinct='+str(db_summary['distinct_uid'])+'.','- people row `body[30:99]` 是 69B：block byte `0..14` 为 15 个位置值，`15..68` 为 54 个 PD 属性；字段逐字节顺序见 JSON `o1_database_evidence.verified_69B_layout.mapping`。','- O1 的 `player_attribute_validation.json` 有 5 个样本的源块与 `editor.exe` native reader 全 69B 比对，read offset=30、caller VA `0x140D50E25`。这证明磁盘→O1 DB/L3 reader，不直接证明 game_plugin.dll 对象字段偏移。','', '## RTTI/对象分层证据','']
    for c in selected:
        if c['name'] in {'.?AVPERSON@db@@','.?AVPLAYER@db@@','.?AVBASIC_PERSON@db@@','.?AVACTUAL_PERSON@db@@','.?AVACTUAL_PLAYER@db@@','.?AVVIRTUAL_PLAYER@db@@','.?AVACTUAL_PLAYER_AND_NON_PLAYER@db@@'}:
            report.append(f"- `{c['name']}` TD `0x{c['td_rva']:X}`；vftables `"+', '.join(f"0x{v['vftable_rva']:X}(object_offset={v['object_offset']},slots={v['slot_count']})" for v in c['vftables'])+f"`；constructors={len(c['constructor_candidates'])}")
            if c['vftables']:
                report.append('  - slot functions: '+', '.join(f"0x{x['function_rva']:X}" for x in c['virtual_slots']))
    report += ['', '## 可证伪边界','', '- `ACTUAL_PLAYER` secondary vftable 在 M5 有 `object_offset=648` 的构造 LEA 安装证据；这给出一个子对象/vptr 锚点，不是完整类大小，也不能将 O1 69B 块直接加到 648。','- JSON 中保留构造函数、虚函数与一跳直接 callees 的字节/RVA、内存位移和可能的间接 call `[reg+disp]` 形态；位移是原始机器码观察，不擅自命名为成员。','- **磁盘 69B → game_plugin runtime fields 的逐字段映射：unknown / 本轮未闭合。** O1 的 L3 reader 来自 editor.exe；跨二进制且缺少一条已验证读取链，因此不以恰好相同的偏移作推断。','- 完整对象尺寸、PLAYER 没有 vtable 的含义、所有虚函数语义、PD byte 对象偏移均未被本轮证据证明。','', '详细拓扑、构造候选、虚表槽、线性反汇编、字段位移、虚调用样式、O1 schema 与五人 L3 字节校验见 `m7_sim_player_runtime_layout.json`。', '', '## 限制','', '只读查询 M5/O4/O1；目标 DLL read-only。线性反汇编非 CFG/decompiler；call closure 一跳且只含直接调用；字段偏移不等于字段语义。']
    (OUT/'M7_R4_REPORT.md').write_text('\n'.join(report)+'\n',encoding='utf-8'); (OUT/'M7_R4_DONE.md').write_text('M7 第4轮静态拓扑/反汇编提取完成。O1 磁盘块→SQLite/L3 reader 已闭合；game_plugin.dll 对象字段逐字节映射仍 unknown。\n',encoding='utf-8')
    print(json.dumps(result['selection'],ensure_ascii=False)); print(json.dumps(db_summary,ensure_ascii=False)[:1200]); return 0
if __name__=='__main__':
    try: raise SystemExit(main())
    except Exception as e: print(f'FATAL: {e}',file=sys.stderr); raise SystemExit(2)
