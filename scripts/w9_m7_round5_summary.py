#!/usr/bin/env python3
"""Consolidate M7 rounds 1-4 and rerun cross-artifact consistency checks."""
from __future__ import annotations
import argparse, hashlib, json, sqlite3, sys
from pathlib import Path
import fm27_config as cfg

OUT=cfg.SCRATCH_DIR/'w9_marathon'/'m7_sim_core_classes'/'out'
SOURCES={
 'round1':OUT/'m7_sim_core_classes.json',
 'round2':OUT/'m7_sim_core_disassembly.json',
 'round3':OUT/'m7_sim_finance_disassembly.json',
 'round4':OUT/'m7_sim_player_runtime_layout.json',
 'o1_validation':cfg.SCRATCH_DIR/'w8_deep_overnight'/'o1_full_sqlite_warehouse'/'out'/'player_attribute_validation.json',
 'o1_sqlite':cfg.SCRATCH_DIR/'w8_deep_overnight'/'o1_full_sqlite_warehouse'/'out'/'fm27_warehouse.sqlite',
}
REPORTS=[OUT/'REPORT.md',OUT/'M7_R2_REPORT.md',OUT/'M7_R3_REPORT.md',OUT/'M7_R4_REPORT.md']

def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
    return h.hexdigest()
def load(p): return json.loads(p.read_text(encoding='utf-8'))
def compact_class(c):
    return {'name':c.get('name'),'type_descriptor_rva':c.get('type_descriptor_rva',c.get('td_rva')),
      'vftables':[{'vftable_rva':v.get('vftable_rva'),'object_offset':v.get('object_offset'),'slot_count':v.get('slot_count')} for v in c.get('vftables',[])],
      'virtual_slots':[{'vtable_rva':v.get('vftable_rva'),'slot':v.get('slot'),'function_rva':v.get('function_rva')} for v in c.get('virtual_slots',[])],
      'constructors':[{'constructor_rva':v.get('constructor_rva'),'object_offset':v.get('object_offset'),'lea_instruction_rva':v.get('lea_instruction_rva')} for v in c.get('constructors',c.get('constructor_candidates',[]))],
      'base_names':list(dict.fromkeys(b.get('type_name') for b in c.get('base_classes',c.get('rtti_base_entries_excluding_self',[])) if b.get('type_name')))}
def checks_and_summary():
    missing=[str(p) for p in SOURCES.values() if not p.is_file()]
    missing += [str(p) for p in REPORTS if not p.is_file()]
    if not cfg.GAME_PLUGIN_DLL.is_file(): missing.append(str(cfg.GAME_PLUGIN_DLL))
    if missing: raise FileNotFoundError('required M7/O1 inputs missing: '+', '.join(missing))
    r1,r2,r3,r4,validation=map(load,[SOURCES[k] for k in ('round1','round2','round3','round4','o1_validation')])
    integrity=sqlite3.connect(f"file:{SOURCES['o1_sqlite'].as_posix()}?mode=ro",uri=True).execute('pragma integrity_check').fetchone()[0]
    check={'inputs_exist':True,'dll_sha256_consistent':len({r2['dll_sha256'],r3['sha256'],r4['sha256'],sha(cfg.GAME_PLUGIN_DLL)})==1,
      'o1_integrity_check':integrity,'o1_player_rows':int(sqlite3.connect(f"file:{SOURCES['o1_sqlite'].as_posix()}?mode=ro",uri=True).execute('select count(*) from player_attributes').fetchone()[0]),
      'o1_unique_uid':int(sqlite3.connect(f"file:{SOURCES['o1_sqlite'].as_posix()}?mode=ro",uri=True).execute('select count(distinct uid) from player_attributes').fetchone()[0]),
      'o1_five_fixture_all_ok':all(x.get('ok') and x.get('all_69_bytes_equal_L3_native') and x.get('L3_native_block_offset')==30 for x in validation.get('fixtures',{}).values()),
      'o1_69_byte_contract':r4['o1_database_evidence']['verified_69B_layout']['block_bytes']==69 and r4['o1_database_evidence']['verified_69B_layout']['position_bytes']==15 and r4['o1_database_evidence']['verified_69B_layout']['PD_bytes']==54,
      'round1_expected_counts':(r1['metadata']['matched_type_count'],r1['metadata']['matched_virtual_table_count'],r1['metadata']['matched_virtual_slot_count'],r1['metadata']['matched_constructor_candidate_count'])==(880,574,1015,1140),
      'round2_reported_unknowns_preserved':all(r2['conclusions'][k].startswith('unknown') for k in ('injury_trigger','recovery_days','fitness_update','morale_update')),
      'round3_float_constant_count':sum(len(x['float_constants']) for x in r3['functions']),
      'round4_runtime_field_map_unknown':r4['mapping_conclusion']['db_bytes_to_game_plugin_runtime_offsets'].startswith('unknown')}
    check['ok']=all((v is True) if isinstance(v,bool) else (v=='ok' or v>0) for k,v in check.items() if k not in ('ok','o1_integrity_check','o1_player_rows','o1_unique_uid','round3_float_constant_count')) and check['o1_integrity_check']=='ok' and check['o1_player_rows']==521500 and check['o1_unique_uid']==521500 and check['round3_float_constant_count']==0
    focus1=[c for c in r1['classes'] if any(q in c['name'].upper() for q in ('INJURY_MANAGER','MORALE_MANAGER','PITCH_CONDITION_MANAGER','CONTRACT_MANAGER','FINANCE_MANAGER','BOARD_TAKEOVER_MANAGER','ACTUAL_PLAYER@DB','ACTUAL_PERSON@DB','BASIC_PERSON@DB','PERSON@DB','PLAYER@DB'))]
    focus3=[c for c in r3['classes'] if any(q in c['name'].upper() for q in ('CONTRACT_MANAGER','FINANCE_MANAGER','BOARD_TAKEOVER_MANAGER','BOARD_CONFIDENCE','STARTING_CONFIDENCE','CLUB_FINANCE','CLUB_REPUTATION','MANAGER_REPUTATION'))]
    focus4=r4['runtime_classes']
    source_meta={k:{'path':str(p),'sha256':sha(p),'size_bytes':p.stat().st_size} for k,p in SOURCES.items()}
    summary={'title':'M7 rounds 1-4 consolidated static architecture evidence','binary':{'name':'game_plugin.dll','sha256':r2['dll_sha256'],'evidence_type':'read-only static analysis; no runtime attach'},'sources':source_meta,
      'validation':check,
      'rounds':{
       'round1':{'scope_terms':r1['metadata']['scope_terms'],'counts':{k:r1['metadata'][k] for k in ('matched_type_count','matched_virtual_table_count','matched_virtual_slot_count','matched_constructor_candidate_count','adjacent_inheritance_edge_count','call_graph_functions_with_evidence')},'focus_class_count':len(focus1),'focus_classes':[compact_class(c) for c in focus1],'source_report':str(REPORTS[0])},
       'round2':{'scope':r2['selection'],'class_count':len(r2['classes']),'function_count':len(r2['candidate_functions']),'float_constant_count':sum(len(x['referenced_float_constants']) for x in r2['candidate_functions']),'manager_classes':[compact_class(c) for c in r2['classes'] if any(q in c['name'].upper() for q in ('INJURY_MANAGER','MORALE_MANAGER','PITCH_CONDITION_MANAGER'))],'conclusions':r2['conclusions'],'source_report':str(REPORTS[1])},
       'round3':{'selection':r3['selection'],'core_manager_classes':[compact_class(c) for c in focus3 if any(q in c['name'].upper() for q in ('CONTRACT_MANAGER','FINANCE_MANAGER','BOARD_TAKEOVER_MANAGER'))],'finance_and_confidence_marker_strings':[x for x in r3['domain_marker_strings'] if x['text'].startswith('/GAME/') and any(z in x['text'].upper() for z in ('CONTRACT','FINANCE','BOARD','CONFIDENCE','BUDGET'))],'float_constant_count':check['round3_float_constant_count'],'evidence_status':r3['evidence_status'],'source_report':str(REPORTS[2])},
       'round4':{'selection':r4['selection'],'runtime_classes':[compact_class(c) for c in focus4],'o1_database_evidence':r4['o1_database_evidence'],'mapping_conclusion':r4['mapping_conclusion'],'source_report':str(REPORTS[3])}},
      'cross_round_conclusions':['RTTI/vtable/constructor evidence gives a broad management and simulation type topology, not a complete call graph or semantic proof.','Round 2 did not establish injury trigger, recovery days, fitness formula, or morale update arithmetic.','Round 3 identifies contract/finance/board manager slots and process/configuration labels; wage/contract/budget/confidence/reputation update formulas remain unproven; no SS/SD floating constants were recovered in selected code.','Round 4 establishes the O1 69B disk/SQLite/editor-native-reader closure and selected runtime subobject/vptr offsets, but dikey-byte-to-game_plugin.dll object-field mapping remains unknown.','No runtime process was started or attached; all statements are static evidence with stated limits.'],
      'complete_artifact_index':{k:str(v) for k,v in {**SOURCES,**{f'round{i}_report':p for i,p in enumerate(REPORTS,1)}}.items()}}
    return summary,check

def make_report(s):
    r=s['rounds']; v=s['validation']; lines=['# M7 第5轮：FM27 生涯模拟核心架构综合报告','','## 1. 执行摘要','',f"本报告汇总 M7 第1–4轮 RTTI/虚表拓扑、静态反汇编、O4 直接调用邻域、常量扫描与 O1 玩家属性记录校验。目标二进制 `game_plugin.dll` SHA-256：`{s['binary']['sha256']}`。仅做只读静态分析，未启动或挂接游戏/编辑器。",'',f"综合自检：**{'PASS' if v['ok'] else 'FAIL'}**；O1 SQLite integrity=`{v['o1_integrity_check']}`，player_attributes={v['o1_player_rows']:,} 行，uid distinct={v['o1_unique_uid']:,}，69B 五样本 native-reader 验证={'PASS' if v['o1_five_fixture_all_ok'] else 'FAIL'}。",'', '重要结论：已建立类与子对象拓扑、构造函数候选、虚表槽及一跳调用证据，但不把 manager 命名、流程字符串或字符串引用当作算法证明。伤病触发/恢复天数、体能/士气公式、薪资谈判/财政预算/董事会信任/声望更新公式、磁盘属性块到 game_plugin 运行期对象字段的全量映射，在当前证据下仍未闭合。','', '## 2. 证据等级与来源边界','', '| 来源 | 用途 | 边界 |','|---|---|---|', '| M5 `v2701_rtti_vtables.sqlite` | 4,138 类虚表图谱中的 RTTI、继承、虚表、slot、构造候选 | slot 函数以异常目录入口约束；覆盖是保守的，不是所有 ABI 形态 |','| O4 `v2701_plugin_atlas.sqlite` | game_plugin.dll 函数范围、直接调用、字符串/引用图谱 | 直接 call 图；不包含完整 CFG、所有间接虚调用或语义标签 |','| 只读 PE + Capstone | 候选函数线性指令与 RVA、寄存器内存位移 | 不是反编译器；函数体有长度上限，寄存器位移不等于已知成员语义 |','| O1 SQLite + O1 验证产物 | people 行属性区、69B 与字段顺序、SQLite闭合 | O1 的 69B reader L3 证据来自 editor.exe，不能直接移植为 game_plugin 对象布局 |','', '所有支撑 JSON 与源报告列在第 10 节。综合 JSON 不复制数十 MB 反汇编，而保存精简拓扑、关键计数、流程标记、检查结果与源文件哈希；完整字节和指令留在分轮 JSON。','', '## 3. 第1轮：管理器总体拓扑','', '关键词包括 MANAGER、CALENDAR、DAILY、WEEKLY、MONTHLY、INJURY、MORALE、CONTRACT、FINANCE、HAPPINESS。包含匹配存在类别重叠，可能包括 UI、数据库 schema、模板、lambda 与第三方类。',f"- RTTI 类 {r['round1']['counts']['matched_type_count']}；虚表 {r['round1']['counts']['matched_virtual_table_count']}；虚函数槽 {r['round1']['counts']['matched_virtual_slot_count']}；构造候选 {r['round1']['counts']['matched_constructor_candidate_count']}。",f"- M5 base-array 邻接继承边 {r['round1']['counts']['adjacent_inheritance_edge_count']}；带 O4 调用邻域的函数 {r['round1']['counts']['call_graph_functions_with_evidence']}。",'- 这建立了类型拓扑和首轮语义候选池；不能据日/周/月关键词断言精确的 scheduler 或触发顺序。','', '### 3.1 首轮重点 RTTI 类型摘录','', '| RTTI 类型 | 虚表 (对象偏移/slots) | slot 函数 RVA | 构造候选 RVA |','|---|---|---|---|']
    for c in r['round1']['focus_classes']:
        if any(x in (c['name'] or '').upper() for x in ('INJURY_MANAGER','MORALE_MANAGER','PITCH_CONDITION_MANAGER','CONTRACT_MANAGER','FINANCE_MANAGER','BOARD_TAKEOVER_MANAGER','ACTUAL_PLAYER@DB','ACTUAL_PERSON@DB','BASIC_PERSON@DB','PERSON@DB','PLAYER@DB')):
            vt=', '.join(f"0x{x['vftable_rva']:X}(+{x['object_offset']},n={x['slot_count']})" for x in c['vftables']) or '—'; slots=', '.join(f"0x{x['function_rva']:X}" for x in c['virtual_slots']) or '—'; ct=', '.join(f"0x{x['constructor_rva']:X}" for x in c['constructors']) or '—'
            lines.append(f"| `{c['name']}` | {vt} | {slots} | {ct} |")
    lines += ['', '## 4. 第2轮：伤病、体能与士气', '', "范围选择 {} 个 seed，并将 O4 一跳 callee 展开至 {} 个函数；常量引用条目数 {}。".format(r['round2']['scope']['seed_functions'],r['round2']['function_count'],r['round2']['float_constant_count']), '', '### 4.1 类型和流程证据', '', '核心 RTTI 包括 `INJURY_MANAGER`、`PITCH_CONDITION_MANAGER`、`MORALE_MANAGER` 与对应 `MANUAL_SINGLETON`。函数边界、构造候选、虚函数以及一跳 calls 全部保留在 `m7_sim_core_disassembly.json`。O4 字符串库可见如下流程标签：', '', '- Injury：`/GAME/INJURIES/MIDNIGHT_UPDATE`、`PROCESSING_RECOVERIES`、`PROCESSING_DANGER_DATES`、`PROCESSING_PAST_INJURIES`、`PROCESSING_RECURRING_INJURIES`、`PROCESSING_SOCIAL_MEDIA_INJURY_TRIGGERS`。','- Morale：`/GAME/MORALE/UPDATING_CLUB_MORALE`、`UPDATING_MORALE_BASED_UPON_CLUB_SITUATION`、`UPDATING_PLAYER_MOTIVATION_OFFSET`、`UPDATING_PLAYER_MORALE`、`UPDATING_PLAYER_INTERNATIONAL_MORALE`。','- 领域键：`injury_severity_id`、`reoccurring_injury`、`player_injury_susceptibility_id`、`FINISHED_MATCH_CONDITION` 等。', '', '流程标签是字符串存在证据。因 O4 对这些流程字符串没有可用的精确 xref，且类本身的虚函数槽不等价于主模拟实现，目前不能证明触发条件或代码执行顺序。', '', '### 4.2 本轮未闭合问题', '', '- Injury trigger: unknown。','- Recovery duration/day count: unknown。','- Fitness/condition update formula: unknown。','- Player/club morale arithmetic: unknown。','- 精确常量表：未在选定函数中解出 SS/SD 浮点引用。','- 不输出算法伪代码，以免把名称和线性指令误写成实测逻辑。', '', '## 5. 第3轮：合同、财政、董事会与声望', '', f"范围命中 {r['round3']['selection']['matched_types']} 个相关类型，核心类型用于函数选择 {r['round3']['selection']['core_types_used_for_function_selection']} 个，seed {r['round3']['selection']['seed_functions']}，直接 callee 展开后的函数 {r['round3']['selection']['disassembled_functions']}；SS/SD float 常量数 {r['round3']['float_constant_count']}。", '', '### 5.1 核心管理器虚表', '', '| 类型 | vftable | slot RVA | 构造候选 RVA |','|---|---|---|---|']
    for c in r['round3']['core_manager_classes']:
        vt=', '.join('0x%X'%x['vftable_rva'] for x in c['vftables']) or '—'
        slots=', '.join('0x%X'%x['function_rva'] for x in c['virtual_slots']) or '—'
        ct=', '.join('0x%X'%x['constructor_rva'] for x in c['constructors']) or '—'
        lines.append(f"| `{c['name']}` | {vt} | {slots} | {ct} |")
    lines += ['', '### 5.2 财政/合同/信任状态标签', '', 'O4 有以下候选 processing 标签：', '']
    for x in r['round3']['finance_and_confidence_marker_strings']:
        lines.append(f"- `0x{x['rva']:X}` `{x['text']}`")
    lines += ['', '可见静态配置字段名包括 `wage_cap`、`wage_rules_*`、`max_wage_for_salary_cap`、`allowed_yearly_wage_rise`、`yearly_wage_rise_threshold`、`wage_budget_turnover`、`budget_change`、`audit_feature_confidence`、`allow_board_confidence`、`STARTING_CONFIDENCE` 等。它们可作下一轮锚点；字段字符串本身不能给出谈判流程、预算转移公式、置信度阈值或声望增量。','', '- Contract negotiations / wage assignment: 未由数据流闭合。','- Club cash/transfer/wage budget: 未由算术与分支闭合。','- Board confidence: 有 schema/流程标签，但阈值与变化公式未知。','- Club/person reputation: 类/新闻与字段证据不能证明更新运算。','- 未发现所选代码中的 SS/SD 常量引用；整型立即数、索引表、间接加载或未被选中的函数不因此排除。','', '## 6. 第4轮：PERSON / PLAYER / ATTRIBUTE 对象证据','', f"RTTI 精确类 {r['round4']['selection']['exact_class_names'].__len__()}；构造/虚函数 seed {r['round4']['selection']['seed_constructors_and_vslots']}；一跳反汇编函数 {r['round4']['selection']['disassembled_seed_plus_one_hop_functions']}。", '', '### 6.1 O1 69 字节磁盘记录块', '', '`people_db` player body 中 69B slice 为 `body[30:99]`：block offset 0–14 为 15 个位置 (`GK, SW, DL, DC, DR, DM, ML, MC, MR, AML, AMC, AMR, ST, WBL, WBR`)，offset 15–68 为 54 个 `PDxx` 值。O1 把这些字段存入 `player_attributes` 表：521,500 球员记录、uid/ordinal 唯一。O1 报告记录了 whole-file people decoder EOF closure、SQLite integrity 检查和 editor.exe Unicorn reader caller VA `0x140D50E25`。五个 fixture（Haaland、Mbappé、Yamal、Rodri、Courtois）均有 native 69B equal 的验证状态。', '', '### 6.2 运行期 RTTI 与子对象锚点', '', '| 类 | vftable / object_offset | 候选 constructors |', '|---|---|---|']
    for c in r['round4']['runtime_classes']:
        if c['name'] in ('.?AVACTUAL_PERSON@db@@','.?AVACTUAL_PLAYER@db@@','.?AVACTUAL_PLAYER_AND_NON_PLAYER@db@@','.?AVBASIC_PERSON@db@@','.?AVPERSON@db@@','.?AVPLAYER@db@@','.?AVVIRTUAL_PLAYER@db@@'):
            vt=', '.join('0x%X(+%s,slots=%s)'%(x['vftable_rva'],x['object_offset'],x['slot_count']) for x in c['vftables']) or '无识别虚表'
            ct=', '.join('0x%X(+%s)'%(x['constructor_rva'],x['object_offset']) for x in c['constructors']) or '无候选'
            lines.append(f"| `{c['name']}` | {vt} | {ct} |")
    lines += ['', '`ACTUAL_PLAYER` 的 M5 COL/vftable/constructor 证据显示一个 `object_offset=648` 的子对象虚表锚点；`VIRTUAL_PLAYER` 见 `object_offset=48`。这说明多态子对象位置可从 RTTI/vptr 写点中观察，但不能推导完整类大小或成员语义。`PLAYER@db` 在当前精准类型表中没有已识别虚表/构造候选；不据此断言它必然是抽象类。', '', '### 6.3 磁盘到运行期对象的桥接状态', '', '目前已证明：','', '1. 磁盘 people record 的 69B 属性区 → O1 按 `body[30:99]` 拆为位置与 PD 属性列。','2. 五个样本的完整 69B 与 `editor.exe` 原生读取块吻合，O1 artifacts 记录 L3 reader 入口。','3. game_plugin.dll 中 PERSON/ACTUAL_PERSON/ACTUAL_PLAYER 等 RTTI、vtable、constructor stores 与 raw operand displacements 可复核。','', '仍未证明：','', '- O1 中任意一个 69B block byte 对应 game_plugin.dll 实例内哪个 field offset。','- editor.exe 的属性读取偏移能否等价映射到 game_plugin.dll；二进制与调用上下文不同。','- 构造器/虚方法寄存器基址相对 displacement 的具体 C++ 成员名，除非存在额外字段访问 accessor 闭环。','- 完整 PLAYER/PERSON 实例大小、所有多重继承分支和动态分派目标。','', '本轮故将 `db_bytes_to_game_plugin_runtime_offsets` 标为 unknown，不从 `648+byte_index` 或 editor helper offset 直接外推。', '', '## 7. 跨轮拓扑结论与阅读路径','', '四轮组合后可将证据分成三层：','', '1. **生命周期与类型层**：RTTI 名称、继承树、COL object offset、vtable slot、精确构造候选。','2. **行为候选层**：虚函数静态反汇编、一跳直接 callee、M5 string refs、O4 processing/configuration labels。可定位疑似模块，但仍需要完整 CFG、间接调用闭合与参数/对象字段追踪。','3. **磁盘语义层**：O1 69B 磁盘字段及独立 editor reader closure。它和 game_plugin 运行期布局之间仍缺一条可信的映射证据链。','', '### 已验证核心数值', '', '| 项目 | 结果 |','|---|---:|', f"| R1 RTTI keyword classes | {r['round1']['counts']['matched_type_count']} |",f"| R1 vtables / slots / ctor candidates | {r['round1']['counts']['matched_virtual_table_count']} / {r['round1']['counts']['matched_virtual_slot_count']} / {r['round1']['counts']['matched_constructor_candidate_count']} |",f"| R2 disassembled functions | {r['round2']['function_count']} |",f"| R3 disassembled functions | {r['round3']['selection']['disassembled_functions']} |",f"| R4 runtime functions | {r['round4']['selection']['disassembled_seed_plus_one_hop_functions']} |",f"| O1 69B mapped columns | {len(r['round4']['o1_database_evidence']['verified_69B_layout']['mapping'])} |",f"| O1 player rows | {v['o1_player_rows']:,} |",'| O1 native 69B fixtures | 5 / 5 |','', '## 8. 可复跑验证脚本','', '在仓库根目录运行：','', '```powershell','py -V:3.12 -B scripts/w9_m7_round5_summary.py --selftest','py -V:3.12 -B scripts/w9_m7_round5_summary.py','```','', '`--selftest` 只读加载四轮 JSON、O1 SQLite 与五人校验 JSON，核对目标 DLL SHA、首轮计数、O1 integrity/行数/唯一 UID、69B=15+54 与五样本 native-read 状态。默认运行会重新生成本 `REPORT.md`、`m7_round5_summary.json` 和 `m7_round5_validation.json`。报告脚本不启动游戏或编辑器，不改源数据。','', '## 9. 证据限度与后续闭环建议','', '要推进到能写行为伪代码，下一轮应选处理路径 marker 的真正 xref/caller 函数，建立完整 CFG 并解析寄存器/堆对象字段；沿直接和间接调用追踪输入参数、字段读写、数据表索引与阈值常量；最后把 game_plugin 的运行期字段 accessor 与 O1 的 disk→record reader 对齐。对 manager 名称、配置键、新闻文本或 UI actions 的简单字符串命中，不应直接宣称业务公式。','', '## 10. 产物索引、复现输入与哈希','']
    for k,x in s['sources'].items(): lines.append(f"- `{k}`: `{x['path']}`；{x['size_bytes']:,} bytes；SHA-256 `{x['sha256']}`")
    lines += ['', '原始长格式反汇编数据仍保存在分轮 JSON 中；本汇总不复制其机器指令，以避免无必要地重复数十 MB 数据。']
    return '\n'.join(lines)+'\n'

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--selftest',action='store_true'); a=p.parse_args()
    try:
        summary,validation=checks_and_summary()
        if not validation['ok']:
            print(json.dumps(validation,ensure_ascii=False,indent=2),file=sys.stderr); return 1
        if a.selftest:
            print(json.dumps(validation,ensure_ascii=False)); return 0
        OUT.mkdir(parents=True,exist_ok=True)
        (OUT/'m7_round5_summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        (OUT/'m7_round5_validation.json').write_text(json.dumps(validation,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        (OUT/'REPORT.md').write_text(make_report(summary),encoding='utf-8')
        print(json.dumps(validation,ensure_ascii=False)); return 0
    except Exception as e:
        print(f'FATAL: {e}',file=sys.stderr); return 2
if __name__=='__main__': raise SystemExit(main())
