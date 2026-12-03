#!/usr/bin/env python3
"""Extract FM27 simulation-related RTTI, vtables, hierarchy and call-neighborhood evidence."""
from __future__ import annotations
import argparse, json, re, sqlite3, sys
from pathlib import Path
import fm27_config as cfg

TASK = "m7_sim_core_classes"
M5 = cfg.SCRATCH_DIR / "w9_marathon" / "m5_full_rtti_vtable_atlas" / "out" / "v2701_rtti_vtables.sqlite"
O4 = cfg.SCRATCH_DIR / "w8_deep_overnight" / "o4_plugin_v2701_rva_atlas" / "out" / "v2701_plugin_atlas.sqlite"
OUT = cfg.SCRATCH_DIR / "w9_marathon" / TASK / "out"
TERMS = ("MANAGER", "CALENDAR", "DAILY", "WEEKLY", "MONTHLY", "INJURY", "MORALE", "CONTRACT", "FINANCE", "HAPPINESS")

def ro(path: Path):
    if not path.is_file(): raise FileNotFoundError(path)
    return sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)

def extract(m5_path: Path, o4_path: Path):
    db=ro(m5_path); db.row_factory=sqlite3.Row
    types={r['type_descriptor_rva']:r['name'] for r in db.execute('select * from types')}
    matched={k:n for k,n in types.items() if any(t in n.upper() for t in TERMS)}
    vtables=db.execute('select * from vftables').fetchall()
    bytd={}
    for v in vtables: bytd.setdefault(v['type_descriptor_rva'],[]).append(dict(v))
    bases_by_col={}
    for b in db.execute('select * from bases order by col_rva,ordinal'):
        bases_by_col.setdefault(b['col_rva'],[]).append(dict(b))
    locators_by_td={}
    for r in db.execute('select * from locators'):
        locators_by_td.setdefault(r['type_descriptor_rva'],[]).append(dict(r))
    allclass=[]
    for td,name in sorted(matched.items(), key=lambda x:x[1].casefold()):
        locs=locators_by_td.get(td,[])
        bases=[]
        for loc in locs:
            bases.extend(b for b in bases_by_col.get(loc['col_rva'],[]) if b['type_name'] != name)
        constructors=[dict(x) for x in db.execute('select * from class_constructors where type_descriptor_rva=? order by constructor_rva,lea_instruction_rva',(td,))]
        slots=[]
        for vt in bytd.get(td,[]):
            slots.extend(dict(x) for x in db.execute('select * from virtual_slots where vftable_rva=? order by slot',(vt['vftable_rva'],)))
        allclass.append({'type_descriptor_rva':td,'name':name,'matched_terms':[t for t in TERMS if t in name.upper()],
          'locators':locs,'base_classes':bases,'vftables':bytd.get(td,[]),'virtual_slots':slots,'constructors':constructors})
    # Include adjacent classes in the inheritance graph, preserving direct base/derived edges.
    edges=[]
    for r in db.execute('select distinct b.type_name,t.name as derived,b.ordinal,b.mdisp,b.pdisp,b.vdisp,b.attributes from bases b join locators l on l.col_rva=b.col_rva join types t on t.type_descriptor_rva=l.type_descriptor_rva'):
        if r['type_name'] != r['derived']:
            edges.append(dict(r))
    selected=set(matched.values())
    adjacency=[e for e in edges if e['derived'] in selected or e['type_name'] in selected]
    # O4 direct call graph neighborhood of virtual slots for matched classes
    o=ro(o4_path); o.row_factory=sqlite3.Row
    fns={s['function_rva'] for c in allclass for s in c['virtual_slots']}
    fn_details={}
    for fn in sorted(fns):
        calls=[dict(r) for r in o.execute('select insn_rva,target_rva,fn_rva,target_fn,kind from calls where fn_rva=? order by insn_rva',(fn,))]
        strings=[dict(r) for r in o.execute('select insn_rva,target_rva,kind,target_text from refs where fn_rva=? and target_text is not null order by insn_rva',(fn,))]
        fn_details[fn]={'direct_calls':calls,'referenced_strings':strings}
    # Call destinations associated with related RTTI virtual functions, if any.
    for cls in allclass:
        related=[]
        for slot in cls['virtual_slots']:
            d=fn_details.get(slot['function_rva'],{})
            related.append({'vtable_rva':slot['vftable_rva'],'slot':slot['slot'],'function_rva':slot['function_rva'],**d})
        cls['virtual_function_evidence']=related
    db.close(); o.close()
    return {'metadata':{'scope_terms':list(TERMS),'m5_database':str(m5_path),'o4_database':str(o4_path),'matched_type_count':len(allclass),'matched_virtual_table_count':sum(len(c['vftables']) for c in allclass),'matched_virtual_slot_count':sum(len(c['virtual_slots']) for c in allclass),'matched_constructor_candidate_count':sum(len(c['constructors']) for c in allclass),'adjacent_inheritance_edge_count':len(adjacency),'call_graph_functions_with_evidence':len(fn_details),'evidence_note':'RTTI/vtable/constructor values are static atlas evidence. Name keyword matching is inclusive and categories overlap; schedule-cycle semantics are not established by names alone.'},'classes':allclass,'adjacent_inheritance_edges':adjacency,'virtual_function_call_neighborhoods':{str(k):v for k,v in fn_details.items()}}

def selftest():
    assert 'MANAGER' in TERMS and len(TERMS)==10
    assert 'MANAGER' in '.?AVCAREER_MANAGER@@'
    return True

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--m5',type=Path,default=M5); p.add_argument('--o4',type=Path,default=O4); p.add_argument('--out',type=Path,default=OUT)
    p.add_argument('--selftest',action='store_true')
    a=p.parse_args()
    try:
        if a.selftest: selftest(); print('selftest: OK'); return 0
        data=extract(a.m5,a.o4); a.out.mkdir(parents=True,exist_ok=True)
        (a.out/'m7_sim_core_classes.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
        summary=data['metadata']
        term_counts={t:sum(t in c['name'].upper() for c in data['classes']) for t in TERMS}
        lines=['# M7 第1轮：FM27 生涯模拟核心类拓扑','',f"- 匹配 RTTI 类：{summary['matched_type_count']}",f"- 虚表：{summary['matched_virtual_table_count']}",f"- 虚函数槽：{summary['matched_virtual_slot_count']}",f"- 构造函数候选：{summary['matched_constructor_candidate_count']}",f"- 相邻继承边：{summary['adjacent_inheritance_edge_count']}",f"- 带 O4 调用邻域的函数：{summary['call_graph_functions_with_evidence']}",'','## 范围与解释','',f"关键词：{', '.join(TERMS)}。关键词命中为包含匹配，类目可重叠；完整机器可读清单见 `m7_sim_core_classes.json`。",'逐词命中数：' + '；'.join(f'{t}={term_counts[t]}' for t in TERMS),"静态证据来自 M5 RTTI/虚表/构造函数数据库，调用邻域来自 O4 game_plugin.dll 指令/调用图。当前输出只能建立类型、继承、虚表和直接调用证据，不能仅凭关键词或调用邻域证明日/周/月调度语义；关键日/周/月循环入口与触发条件仍属待定位。","","## 拓扑摘要","",'| 类名 | 命中词 | RTTI 基类/祖先 | 虚表 | 槽 | 构造候选 |','|---|---|---|---:|---:|---:|']
        for c in data['classes']:
            parent=', '.join(dict.fromkeys(b['type_name'] for b in c['base_classes'])) or '（未识别）'
            lines.append(f"| `{c['name']}` | {', '.join(c['matched_terms'])} | {parent} | {len(c['vftables'])} | {len(c['virtual_slots'])} | {len(c['constructors'])} |")
        (a.out/'REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
        (a.out/'DONE.md').write_text('M7 第1轮产物生成成功。详细数据见 REPORT.md 与 m7_sim_core_classes.json。\n',encoding='utf-8')
        print(json.dumps(summary,ensure_ascii=False)); return 0
    except Exception as e:
        print(f'error: {e}',file=sys.stderr); return 2
if __name__=='__main__': raise SystemExit(main())
