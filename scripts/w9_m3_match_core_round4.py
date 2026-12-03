#!/usr/bin/env python3
"""M3 round 4: query O4 named match-engine routines and subsystem call paths."""
import argparse,hashlib,json,sqlite3,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import fm27_config as cfg
import pefile
from capstone import Cs,CS_ARCH_X86,CS_MODE_64
ROOT=cfg.ROOT;DB=ROOT/'scratch/w8_deep_overnight/o4_plugin_v2701_rva_atlas/out/v2701_plugin_atlas.sqlite';OUT=ROOT/'scratch/w9_marathon/m3_match_engine_deep_re/out'
SYMBOLS=['simatch::MATCH_MANAGER::load_tactics','simatch::unpack_tactical_changes','simatch::MATCH::setup_match_data','simatch::MATCH::play','simatch::MATCH::check_for_basic_time_slice_skipping','simatch::MATCH::add_goal_to_stats','simatch::MATCH_BALL::iterate_one_slice','simatch::MATCH_BALL::assess_area_status','simatch::MATCH_BALL::set_on_new_trajectory','simatch::MATCH_PLAYER::setup_basic_tactical_positions','simatch::MATCH_MANAGER::select_eleven_players_ip']
KEY_TEXT=['shot_data','shot_types_used','was_shot_a_goal','fatigue','Conditioning','Heavy Conditioning','Light Conditioning','injury','injury_iH','injury_uH','CBE_END_SHOT_GONE_IN','CBE_END_SHOT_MISSED_TARGET','CBE_END_SHOT_HIT_WOODWORK','CBE_END_SHOT_SAVED','CBE_END_SHOT_BLOCKED']
RTTI_PATTERNS=['%MATCH_MANAGER@simatch%','%GAME_MATCH%','%MATCH@simatch%','%MATCH_PLAYER@simatch%','%MATCH_BALL@simatch%','%MATCH_INJURY%','%INJURE_PLAYER%','%MATCH_DOCTOR%','%MATCH_PHYSIO%','%PLAYER_PHYSIQUE_DATA%','%XG_SHOT_DATA%','%MATCH_MOMENTUM_MANAGER%','%MATCH_PLAYER_RATINGS_MANAGER%','%MATCH_SYSTEM%']

def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--selftest',action='store_true');a=ap.parse_args()
 c=sqlite3.connect('file:'+DB.as_posix()+'?mode=ro',uri=True);c.row_factory=sqlite3.Row
 blob=Path(cfg.GAME_PLUGIN_DLL).read_bytes();pe=pefile.PE(str(cfg.GAME_PLUGIN_DLL),fast_load=True);md=Cs(CS_ARCH_X86,CS_MODE_64);md.detail=False
 def raw(r):
  for s in pe.sections:
   if s.VirtualAddress<=r<s.VirtualAddress+s.Misc_VirtualSize:
    d=r-s.VirtualAddress;return s.PointerToRawData+d if d<s.SizeOfRawData else None
  return None
 def fn(r):
  q=c.execute('select begin_rva,end_rva,unwind_rva,size from functions where begin_rva=?',(r,)).fetchone();return dict(q) if q else None
 def asm(r,size):
  o=raw(r);return [] if o is None else [f'{i.address-0x180000000:08X}: {i.mnemonic} {i.op_str}'.rstrip() for i in md.disasm(blob[o:o+size],0x180000000+r)]
 def calls(r):return [dict(x) for x in c.execute('select insn_rva,target_rva,target_fn,kind from calls where fn_rva=? order by insn_rva',(r,))]
 def callers(r):return [dict(x) for x in c.execute('select insn_rva,fn_rva,target_fn,kind from calls where target_fn=? order by fn_rva,insn_rva limit 100',(r,))]
 named=[]; roots=set()
 for symbol in SYMBOLS:
  hits=[dict(x) for x in c.execute('select rva,text,subsystems from strings where text=?',(symbol,))]
  # A function symbol can appear with a prefix; tolerate one exact symbol-name variant.
  if not hits:hits=[dict(x) for x in c.execute('select rva,text,subsystems from strings where text like ?',(f'%{symbol}',))]
  for h in hits:
   refs=[dict(x) for x in c.execute('select insn_rva,target_rva,fn_rva,kind from refs where target_rva=? order by fn_rva,insn_rva',(h['rva'],))]
   owner=sorted({x['fn_rva'] for x in refs if x['fn_rva'] is not None})
   for r in owner:roots.add(r)
   named.append({'symbol':symbol,'string_rva':h['rva'],'text':h['text'],'subsystems':h['subsystems'],'refs':refs,'functions':[{'function':fn(r),'callers':callers(r),'callees':calls(r),'disassembly':asm(r,min(fn(r)['size'],0x3000))} for r in owner if fn(r)]})
 # Main-loop direct and second-level edges. Keep boundaries explicit: statically scanned call graph only.
 mainr=0x4764AC0; graph=[];seen={mainr};front=[(mainr,0)]
 while front and len(seen)<100:
  r,d=front.pop(0);f=fn(r)
  if not f:continue
  cs=calls(r);graph.append({'function':f,'depth':d,'callers':callers(r),'callees':cs,'disassembly':asm(r,min(f['size'],0x3000))})
  if d<2:
   for e in cs:
    t=e['target_fn']
    if t and t not in seen and fn(t):seen.add(t);front.append((t,d+1))
 # Human-readable injury/fitness/shot strings: only exact candidate string refs, not all vaguely similar text.
 keyed=[]
 for text in KEY_TEXT:
  for h in c.execute('select rva,text,subsystems from strings where text=?',(text,)):
   rr=[dict(x) for x in c.execute('select insn_rva,fn_rva,kind from refs where target_rva=?',(h['rva'],))]
   keyed.append({'query':text,'rva':h['rva'],'text':h['text'],'subsystems':h['subsystems'],'refs':rr})
 rtti=[]
 for p in RTTI_PATTERNS:
  rtti.extend([dict(x) for x in c.execute('select rva,text from rtti_names where text like ?',(p,))])
 rtti_unique={x['rva']:x for x in rtti};rtti=sorted(rtti_unique.values(),key=lambda x:x['rva'])
 # Check calls specifically named by requested anchors.
 result={'dll_sha256':hashlib.sha256(blob).hexdigest(),'atlas':str(DB),'named_symbol_xrefs':named,'main_loop_call_graph_depth2':graph,'fitness_injury_shot_string_xrefs':keyed,'relevant_rtti_candidates':rtti,
  'assessment':{'main_loop':'O4 anchors MATCH::play at 0x004764AC0; its direct callee 0x004765030 contains the slice/update path; named check_for_basic_time_slice_skipping is 0x004768D70 and MATCH_BALL::iterate_one_slice is called from 0x0047606D0. This is a static direct-call chain, not a complete state machine.','tactics':'MATCH_MANAGER::load_tactics string xref belongs to 0x00095100; unpack_tactical_changes belongs to 0x04BABCC0. Function body, callers, error branches and calls are included.','shot':'shot_data and shot_types_used schema keys are referenced by 0x0429B960; was_shot_a_goal by 0x042B77D0; CBE shot event strings are registered from the momentum table initializer 0x04BCDAC0. These references establish data/serialization routes, not the shot probability/decision algorithm.','fitness_injury':'RTTI candidates include MATCH_PLAYER, MATCH_DOCTOR, MATCH_PHYSIO, INJURE_PLAYER and MATCH_INJURY_INPUT; strings such as fatigue/Conditioning resolve mostly outside match-loop code. Thus types/subsystems are visible, but no precise fatigue accumulation or injury probability routine was identified by O4 string xrefs in this round.','limits':'Function-name strings are reference anchors; O4 exception intervals are not guaranteed source functions, and its CFG/calls are incomplete. No claim that all runtime paths or indirect virtual calls were recovered.'}}
 OUT.mkdir(parents=True,exist_ok=True);(OUT/'m3_match_core_round4.json').write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf-8')
 lines=['# M3 第 4 轮：比赛模拟主循环与关键子系统','',f"- DLL SHA-256：`{result['dll_sha256']}`；数据来源：O4 `strings`/`refs`/`functions`/`calls`/`rtti_names`。",'', '## 请求函数与引用路径']
 for item in named:
  funcs=', '.join(f"0x{x['function']['begin_rva']:08X}" for x in item['functions'] if x['function'])
  lines.append(f"- `{item['text']}` RVA `0x{item['string_rva']:08X}` → {funcs or '(无 refs)'}")
 lines += ['', '## 主循环结构（静态 direct-call 证据）','', '- `MATCH::play` → `0x004765030` 更新/切片调度路径 → `MATCH::check_for_basic_time_slice_skipping` (`0x004768D70`)；其中球体推进路径包含 `0x0047606D0`，`MATCH_BALL::iterate_one_slice` 字符串 xref 位于该函数。`MATCH::play` 同时对已 setup 状态作检查，并调用若干 match/event/update helper。', '- `MATCH::setup_match_data` (`0x04B99A90`) 建立 match data；`MATCH::add_goal_to_stats` (`0x001830D0`) 更新进球统计。各函数反汇编、caller/callee 边与 2 层 play 调用图在 JSON。', '- 主循环结构与边来自静态指令扫描；间接调用/虚调用没有完整解析，不等同完整模拟状态机。', '', '## 战术、射门、体能与伤病']
 lines += ['', '- `MATCH_MANAGER::load_tactics` 精确字符串引用到 `0x00095100`，caller 包括 `0x00093C90` 和 `0x044E6FD0`；`simatch::unpack_tactical_changes` 引用到 `0x04BABCC0`，多个 caller 的上游边与失败日志均列在 JSON。', '- 射门数据字段 `shot_data`、`shot_types_used` 引用到 `0x0429B960`；`was_shot_a_goal` 引用到 `0x042B77D0`。`CBE_END_SHOT_*` 事件名由 `0x04BCDAC0` 表字段注册函数引用。它们支持射门事件/数据传递的结构描述，但不证明射门判定或 xG 算法。', '- RTTI 有 `MATCH_PLAYER`、`MATCH_DOCTOR`、`MATCH_PHYSIO`、`INJURE_PLAYER` 与 `MATCH_INJURY_INPUT` 等类型候选；`fatigue`/`Conditioning` 文字引用不在已锚定的比赛主循环链上。本轮没有从 O4 恢复可确认的体能衰减或伤病判定函数，故不把训练/新闻字符串误作引擎函数。', '- `load_tactics`、`unpack_tactical_changes`、main loop、shot/fatigue/injury 候选的完整 SQL xrefs 和函数反汇编参见 `m3_match_core_round4.json`。', '', '## 证据边界','', 'O4 的函数名字符串/引用用于定位线索；函数区间来自 Exception Directory，直接 call 图不覆盖虚调用，RIP 扫描也可能遗漏非 RIP 数据访问。本报告给出能由当前静态图谱支持的模拟结构，不宣称完全恢复主循环或健康/射门判定算法。','']
 (OUT/'REPORT_round4.md').write_text('\n'.join(lines),encoding='utf-8')
 (OUT/'DONE_round4.md').write_text('# DONE — M3 round 4\n\nO4 query and function-disassembly capture complete. JSON: `m3_match_core_round4.json`. Static callgraph boundaries and unconfirmed health/shot behavior are documented in REPORT_round4.md.\n',encoding='utf-8')
 if a.selftest:
  assert any(x['symbol']=='simatch::MATCH_MANAGER::load_tactics' and x['functions'] for x in named)
  assert any(x['symbol']=='simatch::unpack_tactical_changes' and x['functions'] for x in named)
  assert graph and graph[0]['function']['begin_rva']==mainr
 print(f'Wrote round4 outputs: symbols={len(named)}, main-loop nodes={len(graph)}, RTTI={len(rtti)}')
 return 0
if __name__=='__main__':
 try:raise SystemExit(main())
 except Exception as e:print('FATAL:',repr(e),file=sys.stderr);raise SystemExit(2)
