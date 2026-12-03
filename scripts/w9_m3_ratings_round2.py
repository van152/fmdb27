#!/usr/bin/env python3
"""M3 round 2: trace rating data registrations and summarize decoded JSB payload."""
import argparse, hashlib, json, os, sqlite3, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import fm27_config as cfg
import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_64

ROOT=Path(os.environ.get('FM27_RESEARCH_ROOT', str(cfg.WORK_DIR)))
DB=Path(os.environ.get('FM27_ATLAS_DB', str(ROOT/'atlas/v2701_plugin_atlas.sqlite')))
JSB=Path(os.environ.get('FM27_JSB_DECODED_DIR', str(ROOT/'decoded_core/shared__data__simatch.fmf/simatch')))/'player_ratings_data.jsb.json'
OUT=Path(os.environ.get('FM27_RESEARCH_OUT', str(ROOT/'reports/m3_match_engine')))
INIT=0x03A99960; HANDLER=0x0011E100
GLOBAL={0x0587F170:'player_ratings_data',0x0587F178:'coefficients',0x0587F180:'version',0x0587F188:'name',0x0587F190:'role_data',0x0587F198:'role_lookup_data',0x0587F1A0:'start_value',0x0587F1A8:'role',0x0587F1B0:'index',0x0587F1B8:'value',0x0587F1C0:'values',0x0587F1C8:'positive_multiplier',0x0587F1D0:'negative_multiplier'}

def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--selftest',action='store_true');a=ap.parse_args()
 if not DB.is_file() or not JSB.is_file(): raise SystemExit('missing O4 or decoded JSB input')
 c=sqlite3.connect('file:'+DB.as_posix()+'?mode=ro',uri=True);c.row_factory=sqlite3.Row
 image=Path(cfg.GAME_PLUGIN_DLL).read_bytes();pe=pefile.PE(str(cfg.GAME_PLUGIN_DLL),fast_load=True)
 def raw(rva):
  for s in pe.sections:
   if s.VirtualAddress<=rva<s.VirtualAddress+s.Misc_VirtualSize:
    d=rva-s.VirtualAddress
    return s.PointerToRawData+d if d<s.SizeOfRawData else None
  return None
 md=Cs(CS_ARCH_X86,CS_MODE_64);md.detail=False
 def asm(rva,size):
  o=raw(rva)
  return [] if o is None else [f'{i.address-0x180000000:08X}: {i.mnemonic} {i.op_str}'.rstrip() for i in md.disasm(image[o:o+size],0x180000000+rva)]
 def fn(rva):
  x=c.execute('select begin_rva,end_rva,unwind_rva,size from functions where begin_rva=?',(rva,)).fetchone()
  return dict(x) if x else None
 def calls(rva):
  return [dict(x) for x in c.execute('select insn_rva,target_rva,target_fn,kind from calls where fn_rva=? order by insn_rva',(rva,))]
 def incoming(rva):
  return [dict(x) for x in c.execute('select insn_rva,fn_rva,target_fn,kind from calls where target_fn=? order by fn_rva,insn_rva limit 500',(rva,))]
 # Data schema registered by 0x3A99960 into global slots consumed in 0x11E100.
 slotrefs=[]
 for addr,name in GLOBAL.items():
  rr=[dict(x) for x in c.execute('select insn_rva,fn_rva,kind from refs where target_rva=? order by fn_rva,insn_rva',(addr,))]
  slotrefs.append({'slot_rva':addr,'field':name,'refs':rr})
 # Pull tagged-string RIP references and direct caller/callee neighborhoods.
 focus=[INIT,HANDLER]
 neighborhoods=[]
 for rva in focus:
  f=fn(rva)
  neighborhoods.append({'function':f,'incoming':incoming(rva),'outgoing':calls(rva),'disassembly':asm(rva,min(f['size'],0x6000)) if f else []})
 callees=sorted({x['target_fn'] for x in calls(HANDLER) if x['target_fn'] and x['target_fn'] in [q[0] for q in c.execute('select begin_rva from functions')]})
 called=[{'function':fn(t),'incoming':incoming(t),'outgoing':calls(t),'disassembly':asm(t,min((fn(t) or {}).get('size',0),0x1000))} for t in callees]
 # Decoded JSB is authoritative configuration values; preserve coefficient arrays by nesting depth.
 source=json.loads(JSB.read_text(encoding='utf-8'));exp=source['data']['values'][0]['expected_score_data']
 multiplier=[{k:x.get(k) for k in ('name','positive_multiplier','negative_multiplier')} for x in exp]
 node=exp[-1].get('role_data',[{}])[0].get('coefficients',[]);coefficient_sets=[];depth=0;tail=None
 while node:
  coefficient_sets.append({'depth_order':depth,'coefficients':[{'name':x.get('name'),'value':x.get('value')} for x in node]})
  tail=node[-1];node=tail.get('coefficients',[]);depth+=1
  if depth>128: raise RuntimeError('coefficient nesting exceeds safety limit')
 role_lookup=tail.get('role_lookup_data',[]) if tail else []
 # Include all schema scalar metadata found in the terminal node and nested data.
 terminal={k:v for k,v in tail.items() if k not in ('coefficients','role_lookup_data')} if tail else {}
 terminal_meta=role_lookup[-1] if role_lookup else {}
 coeff_names=[]
 for r in coefficient_sets:
  coeff_names.extend(x['name'] for x in r['coefficients'] if x['name'] is not None)
 summary={'source_file':str(JSB),'jsb_sha256':source['_meta']['sha256'],'jsb_bytes':source['_meta']['byte_length'],'record_count':source['_meta']['record_count'],
  'rating_baseline_start_value':terminal_meta.get('start_value'),'version':{k:v for k,v in terminal_meta.items() if k.startswith('version')}, 'role_table_metadata':terminal_meta,
  'expected_score_multipliers':multiplier,'nested_coefficient_set_count':len(coefficient_sets),'coefficients_per_set':sorted({len(x['coefficients']) for x in coefficient_sets}),
  'coefficient_names':list(dict.fromkeys(coeff_names)),'coefficient_sets':coefficient_sets,'role_lookup_data':role_lookup,'terminal_fields':terminal,
  'selected_coefficient_ranges':{name:{'min':min(v for v in vals if v is not None),'max':max(v for v in vals if v is not None),'distinct':sorted(set(v for v in vals if v is not None))} for name in ['90min Adjuster','Goals','Assists','Tackles Won','Clean Sheet','Saves','Team Goals For','Team Goals Conceded'] if (vals:=[next((q['value'] for q in z['coefficients'] if q['name']==name),None) for z in coefficient_sets]) and any(v is not None for v in vals)}}
 result={'dll_sha256':hashlib.sha256(image).hexdigest(),'db':str(DB),'anchor_registration_function':{'function':fn(INIT),'incoming':incoming(INIT),'outgoing':calls(INIT),'disassembly':asm(INIT,0x200)},
  'rating_data_consumer_or_loader':{'function':fn(HANDLER),'incoming':incoming(HANDLER),'outgoing':calls(HANDLER),'disassembly':asm(HANDLER,fn(HANDLER)['size']) if fn(HANDLER) else []},
  'global_slots':slotrefs,'called_functions_one_hop':called,'decoded_data':summary,
  'evidence_limits':['JSB proves configured values; it does not alone prove runtime arithmetic, event application order, real-time update behavior, clamping, or whether coefficients are multiplied/divided by 1000.','The O4 references show data-field globals used by 0x0011E100; that function is a data/schema loader/parser path, not a proven rating-scoring routine.','role_lookup_data masks and nested coefficient-set order are preserved verbatim; no positional mapping is inferred beyond the explicit index-to-role pairs.']}
 OUT.mkdir(parents=True,exist_ok=True)
 (OUT/'m3_player_ratings_round2.json').write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf-8')
 lines=['# M3 第 2 轮：player_ratings_data / expected_score_data','',f"- DLL SHA-256：`{result['dll_sha256']}`",f"- JSB SHA-256：`{source['_meta']['sha256']}`（解码语义 JSON：`{JSB.relative_to(ROOT)}`）",f"- SQL：`player_ratings_data`、`expected_score_data` 均由 `0x03A99960` 注册；13 个字段槽在 `0x0587F170..0x0587F1D0`。O4 中这批槽的读取/写入引用集中在 `0x0011E100`。",'', '## 可复核的配置语义','',f"- 评分起始值：`{summary['rating_baseline_start_value']}`；版本字段：`{summary['version']}`。该值在评分制中看似千分缩放，但“实际除以 1000”需运行时代码确认。",'- Expected-score multiplier（原始整数）：']
 for x in multiplier: lines.append(f"  - {x['name']}: 正向 `{x['positive_multiplier']}`, 负向 `{x['negative_multiplier']}`")
 lines += ['',f"- 期待比分 multiplier 以 1000 为中性基准：1200=配置值的 1.2×、1100=1.1×；只有“Exceed Significant”两项正向 1200、“Exceed”两项正向 1100，其余正负均 1000。负向未见加权。此为表值解释，实际运行时的乘法执行路径尚未由反汇编确认。",'',f"- 嵌套系数表：{len(coefficient_sets)} 组，每组 {summary['coefficients_per_set']} 项；完整逐组 52 项保存于 JSON。事件权重在各组间确有变化：" ]
 for name,rng in summary['selected_coefficient_ranges'].items(): lines.append(f"  - {name}: `{rng['min']}..{rng['max']}`（{len(rng['distinct'])} 个值）")
 lines += ['', '常见事件系数摘录以第 0 组为例（原始整数）：']
 if coefficient_sets:
  for x in coefficient_sets[0]['coefficients']: lines.append(f"  - {x['name']}: `{x['value']}`")
 lines += ['',f"- 位置映射：JSB 明确存有 {len(role_lookup)} 组 `{{index, role}}` mask；原始映射见 JSON。当前证据未证明 30 个嵌套 coefficient sets 与 role_lookup 的一一对应顺序，因此未强行做位置名/系数表映射。",'', '## 反汇编与调用链','',f"- 字段注册器 `0x{INIT:08X}`：没有直接 caller（O4 direct-call 表）；调用 `{len(calls(INIT))}` 次通用字段/注册入口，写入上述全局槽。",f"- `0x{HANDLER:08X}`（大小 `{fn(HANDLER)['size']}` B）：处理字段槽；调用/反向引用明细和完整 disassembly 位于 JSON。其 call-outs 为 loader/runtime utility 候选，未将通用容器/分派函数冒称评分公式。",'- 这里可确证“数据表里有哪些基准和事件项”；不能仅凭 JSB 数值和 loader 汇编，断言实时评分会如何迭代事件或具体千分换算。当前未找到含评分算术/位置修正计算的终端评分例程，故行为链标记 held。','']
 (OUT/'REPORT_round2.md').write_text('\n'.join(lines),encoding='utf-8')
 (OUT/'DONE_round2.md').write_text(f"# DONE — M3 round 2\n\nDecoded rating configuration and traced O4 schema registrations/field slots. JSON: `m3_player_ratings_round2.json`. Assembly/runtime arithmetic conclusions limited as stated in REPORT_round2.md.\n",encoding='utf-8')
 if a.selftest:
  assert summary['rating_baseline_start_value']==6700 and summary['nested_coefficient_set_count']==30
  assert all(x['positive_multiplier']==1200 for x in multiplier[:2])
  assert fn(HANDLER) is not None and len(slotrefs)==13
 print(f"Wrote round2 output: baseline={summary['rating_baseline_start_value']}, coeff_sets={len(coefficient_sets)}, role_masks={len(role_lookup)}")
 return 0
if __name__=='__main__':
 try: raise SystemExit(main())
 except Exception as e: print('FATAL:',e,file=sys.stderr);raise SystemExit(2)
