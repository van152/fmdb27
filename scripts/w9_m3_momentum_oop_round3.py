#!/usr/bin/env python3
"""M3 round 3: O4 xrefs/disassembly plus decoded momentum and OOP tables."""
import argparse,hashlib,json,os,sqlite3,sys,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import fm27_config as cfg
import pefile
from capstone import Cs,CS_ARCH_X86,CS_MODE_64
ROOT=Path(os.environ.get('FM27_RESEARCH_ROOT', str(cfg.WORK_DIR))); DB=Path(os.environ.get('FM27_ATLAS_DB', str(ROOT/'atlas/v2701_plugin_atlas.sqlite')))
BASE=Path(os.environ.get('FM27_JSB_DECODED_DIR', str(ROOT/'decoded_core/shared__data__simatch.fmf/simatch')))
OUT=Path(os.environ.get('FM27_RESEARCH_OUT', str(ROOT/'reports/m3_match_engine')))
ANCHORS={'momentum_weightings_data':0x04F25698,'oop_pitch_proximity_scores':0x050D0F78,'oop_attributes_scoring':0x050D0F93}
INIT={'momentum_weightings_data':0x04BCDAC0,'oop_pitch_proximity_scores':0x03E267F0,'oop_attributes_scoring':0x03E267F0}
SLOTS={'momentum_weightings_data':[0x582BCC8,0x582BCD0,0x582BCD8,0x582BCE0,0x582BCE8,0x582BCF0,0x582BCF8,0x582BD08,0x582BD18],
 'oop_pitch_proximity_scores':[0x58813F8,0x5881408,0x5881410,0x5881418,0x5881420], 'oop_attributes_scoring':[0x5881400,0x5881408,0x5881410,0x5881418,0x5881420]}

def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--selftest',action='store_true');a=ap.parse_args()
 c=sqlite3.connect('file:'+DB.as_posix()+'?mode=ro',uri=True);c.row_factory=sqlite3.Row
 dll=Path(cfg.GAME_PLUGIN_DLL).read_bytes();pe=pefile.PE(str(cfg.GAME_PLUGIN_DLL),fast_load=True);md=Cs(CS_ARCH_X86,CS_MODE_64);md.detail=False
 def raw(r):
  for s in pe.sections:
   if s.VirtualAddress<=r<s.VirtualAddress+s.Misc_VirtualSize:
    d=r-s.VirtualAddress;return s.PointerToRawData+d if d<s.SizeOfRawData else None
  return None
 def fun(r):
  q=c.execute('select begin_rva,end_rva,unwind_rva,size from functions where begin_rva=?',(r,)).fetchone();return dict(q) if q else None
 def dis(r,size):
  o=raw(r);return [] if o is None else [f'{i.address-0x180000000:08X}: {i.mnemonic} {i.op_str}'.rstrip() for i in md.disasm(dll[o:o+size],0x180000000+r)]
 def calls(r):return [dict(x) for x in c.execute('select insn_rva,target_rva,target_fn,kind from calls where fn_rva=? order by insn_rva',(r,))]
 def incoming(r):return [dict(x) for x in c.execute('select insn_rva,fn_rva,target_fn,kind from calls where target_fn=? order by fn_rva,insn_rva limit 200',(r,))]
 # SQL direct anchor references plus any consuming accesses to global field slots.
 anchorq={k:{'rva':v,'text':(lambda q:q[0] if q else None)(c.execute('select text from strings where rva=?',(v,)).fetchone()),'refs':[dict(x) for x in c.execute('select insn_rva,fn_rva,kind,target_text from refs where target_rva=? order by fn_rva,insn_rva',(v,))]} for k,v in ANCHORS.items()}
 slotrefs=[];focus={r for r in INIT.values()}
 for group,slots in SLOTS.items():
  for s in slots:
   rr=[dict(x) for x in c.execute('select insn_rva,fn_rva,kind from refs where target_rva=? order by fn_rva,insn_rva',(s,))]
   slotrefs.append({'group':group,'slot_rva':s,'refs':rr});focus.update(x['fn_rva'] for x in rr if x['fn_rva'])
 # Add functions that directly reference the descriptor's own literal field names.
 for label,r in INIT.items():
  for row in c.execute('select fn_rva from refs where target_rva=?',(ANCHORS[label],)):
   if row[0]:focus.add(row[0])
 details=[]
 for r in sorted(focus):
  f=fun(r)
  if not f:continue
  details.append({'function':f,'incoming':incoming(r),'outgoing':calls(r),'disassembly':dis(r,min(f['size'],0x3000))})
 rtti=[dict(x) for x in c.execute("select rva,text from rtti_names where lower(text) like '%match_momentum_manager%' or lower(text) like '%match_oop_scoring_provider%' or lower(text) like '%pitch_proximity_score%' or lower(text) like '%oop_attribute@match_oop%'")]
 # Extract event momentum table and aggregate without modifying the source JSB.
 momsrc=json.loads((BASE/'momentum_weightings_data.jsb.json').read_text(encoding='utf-8'));mom=momsrc['data']['values']
 mom_groups={}
 for ev in sorted({x['CBE_EVENT_TYPE'] for x in mom}):
  cells=[x for x in mom if x['CBE_EVENT_TYPE']==ev]
  mom_groups[ev]={'row_count':len(cells),'zones':{z:[{'third':x['HORIZONTAL_THIRDS'],'momentum':x['MOMENTUM']} for x in cells if x['VERTICAL_ZONES']==z] for z in sorted({x['VERTICAL_ZONES'] for x in cells})},'min':min(x['MOMENTUM'] for x in cells),'max':max(x['MOMENTUM'] for x in cells)}
 # Traverse OOP pitch configuration tree into default and role-specific couple grids.
 psrc=json.loads((BASE/'oop_pitch_proximity_scores.jsb.json').read_text(encoding='utf-8'));score=psrc['data']['SCORING'][0]['SCORES'][0]
 groups=[]
 def walk_pitch(o):
  if isinstance(o,dict):
   if 'COUPLES' in o and ('Role' in o or o is score):
    couples=[x for x in o['COUPLES'] if isinstance(x,dict) and 'Position' in x]
    groups.append({'role':o.get('Role'),'couple_count':len(couples),'couples':couples})
   for v in o.values():walk_pitch(v)
  elif isinstance(o,list):
   for v in o:walk_pitch(v)
 walk_pitch(score)
 # OOP attribute JSON is a nested list of role-position bitmasks; preserve traversal order.
 asrc=json.loads((BASE/'oop_attributes_scoring.jsb.json').read_text(encoding='utf-8'));attrroot=asrc['data']['SCORING'][0]['SCORES'][0]['ATTRIBUTES'];masks=[]
 def walk_attr(o):
  if isinstance(o,dict):
   if 'RolePosition' in o:masks.append(o['RolePosition'])
   for v in o.values():walk_attr(v)
  elif isinstance(o,list):
   for v in o:walk_attr(v)
 walk_attr(attrroot)
 allcouples=[q for g in groups for q in g['couples']]
 data={'momentum':{'source':str(BASE/'momentum_weightings_data.jsb.json'),'sha256':momsrc['_meta']['sha256'],'record_count_metadata':momsrc['_meta']['record_count'],'row_count':len(mom),'event_groups':mom_groups,'rows':mom,'limits':'Table supplies event/zone/third deltas only; it does not specify temporal integration, decay, bounds, sign handling, or clamp.'},
  'oop_pitch_proximity':{'source':str(BASE/'oop_pitch_proximity_scores.jsb.json'),'sha256':psrc['_meta']['sha256'],'version':psrc['data']['SCORING'][0].get('ME_VERSION'),'group_count':len(groups),'default_and_role_grids':groups,'role_ids':sorted({g['role'] for g in groups if g['role'] is not None}),'couple_count_total':len(allcouples),'Min_range':[min(x['Min'] for x in allcouples),max(x['Min'] for x in allcouples)],'Max_range':[min(x['Max'] for x in allcouples),max(x['Max'] for x in allcouples)]},
  'oop_attributes':{'source':str(BASE/'oop_attributes_scoring.jsb.json'),'sha256':asrc['_meta']['sha256'],'version':asrc['data']['SCORING'][0].get('ME_VERSION'),'RolePosition_mask_count':len(masks),'RolePosition_masks_in_source_order':masks,'limits':'Decoded semantic tree carries role-position masks but no explicit per-attribute numeric weights.'}}
 result={'dll_sha256':hashlib.sha256(dll).hexdigest(),'anchors':anchorq,'global_slot_refs':slotrefs,'functions':details,'rtti_candidates':rtti,'decoded_tables':data,
  'conclusions':{'momentum':'JSB yields 48 configured cells across seven event types. Event-location bonus magnitudes are 2..50; shot-goal events get larger central/final-sixth values. These are configured increments, not proof of runtime accumulation/decay/clamp.','oop':'JSB yields a default coordinate grid and role-specific pitch-proximity grids (raw Min/Max/Position/Side/Role fields) plus 39 RolePosition masks in OOP attribute data. No IP scoring table was present among the decoded simatch core members inspected.','binary':'RIP references identify table/schema registration and common field-parser/container functions. RTTI candidates identify MATCH_MOMENTUM_MANAGER and MATCH_OOP_SCORING_PROVIDER types, but O4 has no verified vtable mapping and the recovered call sites do not expose their scoring methods.'},
  'limitations':['O4 RIP refs and direct call edges are static scan evidence, not a complete CFG or data-flow graph.','No evidence here establishes momentum decay rate, temporal accumulator, clamping bounds, IP scoring formula, or exact runtime interpretation/normalization of pitch Min/Max.']}
 OUT.mkdir(parents=True,exist_ok=True);(OUT/'m3_momentum_oop_round3.json').write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf-8')
 lines=['# M3 第 3 轮：Momentum / OOP scoring','',f"- DLL SHA-256：`{result['dll_sha256']}`",f"- Momentum JSB SHA-256：`{momsrc['_meta']['sha256']}`；OOP proximity：`{psrc['_meta']['sha256']}`；OOP attributes：`{asrc['_meta']['sha256']}`。",'', '## O4 SQL / 反汇编链']
 for label,q in anchorq.items():lines.append(f"- `{label}` `0x{q['rva']:08X}` → "+', '.join(f"0x{x['fn_rva']:08X}" for x in q['refs'] if x.get('fn_rva'))+f"（{len(q['refs'])} 精确 RIP 引用）")
 lines += ['', '- `momentum_weightings_data` 构造/注册位于 `0x04BCDAC0`，实际 anchor xref 直接到数据表；相关全局槽的 SQL 消费/初始化位于 JSON 所列函数。', '- 两个 OOP 表由 `0x03E267F0` 注册；schema 字段涉及 `version_major/minor/release/year`。相关槽读取集中在序列化/字段注册器，不构成评分公式。', '- RTTI 候选包含 `MATCH_MOMENTUM_MANAGER@simatch`、`MATCH_OOP_SCORING_PROVIDER@simatchshared`、`PITCH_PROXIMITY_SCORE`、`OOP_ATTRIBUTE`。O4 无已验证 vtable，因此不能只凭类型名把某条函数边当成评分消费者。', '', '## 数据表能直接确认的内容','',f"- Momentum 有 {len(mom)} 个配置格，7 个事件类型："]
 for ev,q in mom_groups.items():lines.append(f"  - {ev}: {q['row_count']} 格，范围 {q['min']}..{q['max']}")
 lines += ['', '- 具体 momentum 每格与事件/zone/third 的映射在 JSON `decoded_tables.momentum.rows`。比如成功射门：FIFTH_SIXTH 各边路 10、中路 15；FINAL_SIXTH 左/右 25、中路 50。Missed/woodwork/saved/blocked 同位权重较低。',f"- OOP pitch proximity：{len(groups)} 组（default + role-specific），共 {len(allcouples)} 个 position couple。字段原样保留为 Min/Max/Position/Side/Role；详见 JSON。",f"- OOP attributes：{len(masks)} 个 `RolePosition` mask，解码内容未包含逐属性数值权重。",'', '## 可得结论与 held','', '可以恢复“事件/场地区域配置的 momentum 增量”以及 OOP 的角色网格/位置掩码输入表；但静态证据不足以还原动量的累计、衰减、钳位公式，或 OOP/IP 的运行时聚合评分公式。源表只有每事件增量配置，没有时间常数/上限字段；OOP表的运行时比较语义需追到有类型/虚表或消费指令的数据流。解码的 simatch core 目录未见 IP score table。以上项目均 held，不臆测。','']
 (OUT/'REPORT_round3.md').write_text('\n'.join(lines),encoding='utf-8')
 (OUT/'DONE_round3.md').write_text(f"# DONE — M3 round 3\n\nStatic atlas/JSB config analysis complete. JSON: `m3_momentum_oop_round3.json`; momentum cells={len(mom)}, OOP grids={len(groups)}, role masks={len(masks)}. Runtime accumulation/decay/clamp and IP formula held.\n",encoding='utf-8')
 if a.selftest:
  assert len(mom)==48 and len(mom_groups)==7 and len(groups)==118 and len(masks)==39
  assert set(INIT.values())=={0x4bcdac0,0x3e267f0}
 print(f'Wrote round3 outputs: momentum={len(mom)} rows, OOP grids={len(groups)}, masks={len(masks)}')
 return 0
if __name__=='__main__':
 try:raise SystemExit(main())
 except Exception as e:print('FATAL:',repr(e),file=sys.stderr);raise SystemExit(2)
