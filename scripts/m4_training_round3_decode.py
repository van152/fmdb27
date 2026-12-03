#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Round 3 evidence packaging: growth-helper constants/age branches and personality fields."""
from __future__ import annotations
import argparse, hashlib, json, sqlite3, struct, sys
from pathlib import Path
import fm27_config as cfg
sys.path.insert(0, str(cfg.ROOT / "tools" / "reverse_engineering"))
from o8_transfer_disasm_closure import PEView

ATLAS=cfg.SCRATCH_DIR/"w8_deep_overnight"/"o4_plugin_v2701_rva_atlas"/"out"/"v2701_plugin_atlas.sqlite"
O5=cfg.SCRATCH_DIR/"w8_deep_overnight"/"o5_training_growth_algo"/"out"
ROUND2=cfg.SCRATCH_DIR/"w9_marathon"/"m4_training_vtable_deep_re"/"out"/"training_round2_graph.json"
DEEP=cfg.ROOT/"tools"/"game_engine"/"data"/"tracks"/"t23h_growth_code"/"out"/"deep_01407A80.json"
HIDDEN={"adaptability":-0x30,"ambition":-0x2F,"loyalty":-0x2E,"pressure":-0x2D,"professionalism":-0x2C,"sportsmanship":-0x2B,"temperament":-0x2A,"controversy":-0x29}


def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--selftest',action='store_true'); ap.add_argument('--outdir',type=Path,default=ROUND2.parent); a=ap.parse_args()
    try:
        for p in (ATLAS,O5/'training_growth_evidence.json',DEEP,ROUND2):
            if not p.exists(): raise FileNotFoundError(p)
        if a.selftest: print('PASS: O4/O5 and round-2 evidence inputs present'); return 0
        pe=PEView(cfg.GAME_PLUGIN_DLL)
        r2=json.loads(ROUND2.read_text(encoding='utf-8'))
        ev=json.loads((O5/'training_growth_evidence.json').read_text(encoding='utf-8'))
        deep=json.loads(DEEP.read_text(encoding='utf-8'))
        con=sqlite3.connect(ATLAS.resolve().as_uri()+'?mode=ro',uri=True)
        con.row_factory=sqlite3.Row
        function_rva=0x030D4D60
        fr=con.execute('SELECT end_rva FROM functions WHERE begin_rva=?',(function_rva,)).fetchone()
        if not fr: raise RuntimeError('hidden-field handler function not in O4 functions')
        string_refs={}
        for name in [*HIDDEN,'determination']:
            string_refs[name]=[dict(x) for x in con.execute('SELECT s.rva AS string_rva,r.insn_rva,r.fn_rva,s.text FROM strings s LEFT JOIN refs r ON r.target_rva=s.rva WHERE s.text=? ORDER BY r.fn_rva,r.insn_rva',(name,))]
        callers=[dict(x) for x in con.execute('SELECT insn_rva,fn_rva,target_rva,target_fn FROM calls WHERE target_fn=? ORDER BY fn_rva,insn_rva',(function_rva,))]
        # read exact constants from the read-only DLL at their PE RVAs
        consts=[]
        for label,rva,width in [('course_flag_coefficients',0x04DF3F68,8),('multiplier_2_21',0x04DF40DC,4),('saturation_200000',0x04DF40E0,4),('common_200',0x04DC4878,4),('age_related_curve_pair',0x04C04408,8)]:
            b=pe.section_bytes(rva,width)
            vals=list(struct.unpack('<'+('f'*(width//4)),b))
            consts.append({'label':label,'rva':f'0x{rva:X}','va':f'0x{pe.image_base+rva:X}','raw_hex':b.hex(),'float32':vals,
                           'note':'raw bytes read directly from the identified DLL; semantic meaning is bounded by use-site evidence'})
        funcs,meta=pe.runtime_table(); fby={f['begin_rva']:f for f in funcs}
        # Code windows around age conditions and 200 cap. Disassemble parent runtime functions from actual PE.
        from capstone import Cs,CS_ARCH_X86,CS_MODE_64
        md=Cs(CS_ARCH_X86,CS_MODE_64); md.detail=True
        probes=[('age_under_22',0x014087CC),('age_under_16',0x01408A67),('value_200_cap',0x0140AEB0),('age_weight_second_site',0x0140BD80)]
        asm={}
        for label,start in probes:
            f=next((x for x in funcs if x['begin_rva']<=start<x['end_rva']),None)
            if not f: asm[label]={'status':'no O4 runtime range'}; continue
            raw=pe.section_bytes(f['begin_rva'],f['end_rva']-f['begin_rva'])
            rows=[i for i in md.disasm(raw,f['begin_rva']) if start<=i.address<start+0x70]
            asm[label]={'function_rva':f"0x{f['begin_rva']:X}",'instructions':[{'rva':f'0x{i.address:X}','bytes':i.bytes.hex(),'mnemonic':i.mnemonic,'op_str':i.op_str} for i in rows]}
        # Full handler assembly for auditable field/tag mapping.
        raw=pe.section_bytes(function_rva,fr['end_rva']-function_rva)
        handler=[{'rva':f'0x{i.address:X}','bytes':i.bytes.hex(),'mnemonic':i.mnemonic,'op_str':i.op_str} for i in md.disasm(raw,function_rva)]
        for name,refs in string_refs.items():
            for ref in refs:
                if ref['fn_rva'] is not None: ref['function_rva']=f"0x{ref['fn_rva']:X}"
                if ref['insn_rva'] is not None: ref['insn_rva']=f"0x{ref['insn_rva']:X}"
                if ref['string_rva'] is not None: ref['string_rva']=f"0x{ref['string_rva']:X}"
        result={'format':'m4-training-round3-static-evidence-v1','dll':str(cfg.GAME_PLUGIN_DLL),'sha256':hashlib.sha256(pe.data).hexdigest(),
          'evidence_level':'L3 static PE/disassembly; no runtime evidence',
          'round2_scope':{'core_vftables':r2['core_vftable_count'],'unique_methods':r2['method_count'],'finding':'No round-2 vtable method is proven to execute weekly/daily player-growth updates; strongest numeric lead remains the non-vtable O5 candidate RVA 0x01407A80.'},
          'growth_helper':ev,'constants_direct_pe':consts,'age_code_windows':asm,
          'hidden_personality_field_handler':{'function_rva':f'0x{function_rva:X}','end_rva':f"0x{fr['end_rva']:X}",'string_refs':string_refs,
              'string_order_and_observed_offsets':[{ 'name':n,'handler_input_base':'RSI (as assigned at 0x030D4D7C)','observed_byte_offset_from_RSI':off,
                'evidence':'matching handler branch loads/stores byte [RSI+offset] and uses corresponding name-tag literal'} for n,off in HIDDEN.items()],
              'determination':{'status':'no exact determination string RIP ref in O4','note':'Determination is a known visible mental attribute in database schema, but not established as one of these eight hidden-personality fields.'},
              'direct_callers':[{k:(f'0x{v:X}' if isinstance(v,int) else v) for k,v in dict(x).items()} for x in callers],
              'handler_disassembly':handler},
          'age_inference':'Code compares DL with 0x16 at 0x014087D1 and 0x10 at 0x01408A71 in branches that consume a value at [R11+0x56A], normalize it by 10, and call an indirect routine through [0x05273880]. It supports age-gated/scaled behavior in this candidate, but not a complete age curve; DL identity and indirect routine semantics remain unresolved.',
          'pseudo_code_supported':[
            'if course_context == null: take early exit; else course_id = *(u8*)(course_context + 0xB9); course_obj = course_table[course_id] (base/stride recovered in O5).',
            'category = *(u32*)(course_obj + 0x0C); dispatch category through signed-rel32 tables after range checks (three tables, total 192 entries); category labels unresolved.',
            'if category is the branch at RVA 0x01407BD8: weight = (*(u8*)(course_obj + 0x1AA) == 0) ? f32[0x04DF3F68] : f32[0x04DF3F6C]; values are 0.25 and 0.35; this is a flag-selected coefficient, not proven to be attribute-specific weights.',
            'another branch at RVA 0x01407C92 multiplies an accumulator by 2.21 and compares it against 200000.0; the accumulator/domain is unknown.',
            'several later blocks compare/add the exact 200.0 constant at RVA 0x04DC4878; likely a bounded scale/score in context, but not independently proven to be CA or PA.',
            'age_gated_fragment: if (DL < 22) { normalized = signed_word[R11+0x56A] / 10.0; flag = indirect_curve(normalized); adjusted = trunc(normalized + (flag ? +0.5 : -0.5)); adjusted = max(adjusted, 1); } Further code derives an output using this factor; full formula and DL identity unresolved.'
          ],
          'unresolved':{'eight_personality_fields_absolute_person_object_offsets':'unknown; the offsets below are relative to RSI in a generic field/tag handler, not proven absolute player-object offsets.',
            'determination_as_hidden_personality':'not supported; string not xrefed as field by this handler, and not in the eight observed tags.',
            'age_curve_formula':'partial age gates and normalized input only; indirect helper semantics/output mapping unresolved.',
            'CA_PA_budget_and_upper_limit':'not located; 200.0 literal/use sites alone do not prove CA/PA budget or cap.',
            'training_weekly_daily_writeback_condition_fatigue_sharpness_happiness':'not closed by this static evidence.',
            'course_to_attribute_float_table':'unknown; only a two-value flag-selected constant pair proven.'}}
        con.close()
        a.outdir.mkdir(parents=True,exist_ok=True)
        (a.outdir/'training_round3_deep_decode.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
        (a.outdir/'personality_handler_030D4D60.asm').write_text('\n'.join(f"{i['rva']}: {i['bytes']} {i['mnemonic']} {i['op_str']}" for i in handler)+'\n',encoding='utf-8')
        mdtext='''# M4 第3轮：训练成长、浮点、年龄与隐藏人格偏移静态证据\n\n## 样本与证据范围\n\n'''+f"DLL SHA-256 `{result['sha256']}`；证据等级 L3（磁盘 PE 静态解码），无 L4/运行时验证。第2轮覆盖 {r2['core_vftable_count']} 张相关虚表、{r2['method_count']} 个唯一虚函数；没有虚函数被证实为每日/每周成长结算入口。最强计算候选仍是非虚表函数 `0x01407A80`，O5 对其训练语义仍 held。\n\n"
        mdtext+='''## 可支持的伪代码（局部，不是完整公式）\n\n```text\nif course_context == null: return early\ncourse_id = byte(course_context + 0xB9)\ncourse_obj = course_table[course_id]                 // 8-byte stride in O5\ncategory = u32(course_obj + 0x0C)\ncase = signed_rel32_switch(category)                  // 3 tables / 192 targets\n\n// one branch only, RVA 0x01407BD8\nweight = (byte(course_obj + 0x1AA) == 0) ? 0.25f : 0.35f\n\n// another branch, RVA 0x01407C92\naccumulator *= 2.21f\nif accumulator > 200000.0f: ...                      // accumulator meaning unknown\n\n// age-gated fragments, not closed into one curve\nif DL < 22: normalized = i16(R11 + 0x56A) / 10.0f; flag = indirect_curve(normalized)\n             adjusted = max(trunc(normalized + (flag ? +0.5f : -0.5f)), 1)\nif DL <= 16: additional branch with threshold on R12D and float adjustments\n```\n\nO5 还记录多处对 `0x04DC4878` 的 `200.0f` 比较/加法；仅按代码上下文可确认常量参与某些上界/累加路径，不能把它标成 CA/PA 上限。常量原始字节与精确指令窗口在 JSON。\n\n## 八个隐藏人格字段候选：字符串→handler→相对偏移\n\nO4 的精确字符串 RIP-xref 将下列八个标签都关联到同一 field/tag handler `0x030D4D60`。该 handler 在对应分支对 RSI 相对字节位置执行 load/store：\n\n| 标签 | RSI 相对字节偏移 | 证据\n|---|---:|\n'''
        for n,o in HIDDEN.items(): mdtext+=f'| `{n}` | `{o:+#x}` | `0x030D4D60` handler 的匹配标签分支 |\n'
        mdtext+='''\n这是 handler 暂存/记录对象的相对偏移，不足以推定球员主对象绝对偏移。尤其 `determination` 没有该字符串的 O4 精确 RIP 引用，也不在这八个名称中；应视为普通可见精神属性，而非本轮已证实的隐藏人格槽。handler 完整汇编见 `personality_handler_030D4D60.asm`。\n\n## 年龄、CA/PA 与边界\n\n精确指令窗口显示 `DL < 22`（RVA `0x014087D1`）和 `DL <= 16`（RVA `0x01408A71`）的分支使用 `[R11+0x56A] / 10.0`，随后调用间接目标 `0x05273880`，并使用小浮点调整/截断/限幅。DL 的字段身份、间接函数语义、所有分支的输入输出关系尚未闭合，故只确认年龄门控和调整片段，不声称还原年龄曲线。\n\n**未定位** CA/PA 预算、PA ceiling、每周/每日写回，以及 condition/fatigue/sharpness/happiness 的计算方程。既有 O5 明确指出 `0x01407A80` 是大量数值处理候选但训练成长归属 held；字符串邻接/函数名/数值 200 都不能替代对象字段数据流证据。\n\n## 产物\n\n- `training_round3_deep_decode.json`：PE 常量、指令窗口、字符串 xref/handler 偏移、伪代码与未解问题。\n- `personality_handler_030D4D60.asm`：隐藏属性名称 handler 全函数汇编。\n'''
        (a.outdir/'ROUND3_REPORT.md').write_text(mdtext,encoding='utf-8')
        (a.outdir/'ROUND3_DONE.md').write_text('DONE: exported round-3 static evidence; numeric/age/personality findings are explicitly bounded; CA/PA budget and weekly/daily growth remain held.\n',encoding='utf-8')
        print(json.dumps({'output':str(a.outdir/'training_round3_deep_decode.json'),'personality_fields':len(HIDDEN),'handler_instructions':len(handler),'sha256':result['sha256']})); return 0
    except Exception as e: print(f'fatal: {e}',file=sys.stderr); return 2

if __name__=='__main__': raise SystemExit(main())
