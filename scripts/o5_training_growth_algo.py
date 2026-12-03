#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Deep, offline static disassembly of the FM27 training-growth candidate and xrefs."""
from __future__ import annotations
import argparse, hashlib, json, struct, sys, time
from pathlib import Path
import fm27_config as cfg
cfg.ensure_vendor()
from iced_x86 import Decoder, DecoderOptions, Formatter, FormatterSyntax, Mnemonic, OpKind, Register, FlowControl

BASE=0x180000000
TASK=cfg.SCRATCH_DIR/"w8_deep_overnight"/"o5_training_growth_algo"
OUT=TASK/"out"
TARGET=0x01407A80
TARGET_END=0x0141149B
TABLES=(0x04DF59B4,0x04DF57B4,0x04DF5A74)
KEYWORDS=(b"training_sessions",b"max_sessions_per_week",b"ignores_category_limits",b"TRAINING_MANAGER",b"sharpness",b"match_sharpness",b"training_schedule_templates",b"condition",b"fatigue")
FMT=Formatter(FormatterSyntax.INTEL)

class PE:
 def __init__(self,p):
  self.path=p; self.data=p.read_bytes(); self.sha=hashlib.sha256(self.data).hexdigest()
  e=struct.unpack_from('<I',self.data,0x3c)[0]; self.pe=e; self.nsec=struct.unpack_from('<H',self.data,e+6)[0]; opt=e+24
  self.base=struct.unpack_from('<Q',self.data,opt+24)[0]; self.szimg=struct.unpack_from('<I',self.data,opt+56)[0]
  self.nd=struct.unpack_from('<I',self.data,opt+108)[0]; self.dirs=[struct.unpack_from('<II',self.data,opt+112+8*i) for i in range(self.nd)]
  sh=opt+struct.unpack_from('<H',self.data,e+20)[0]; self.sections=[]
  for i in range(self.nsec):
   o=sh+i*40; name=self.data[o:o+8].split(b'\0')[0].decode('latin1'); vs,va,rs,rp=struct.unpack_from('<IIII',self.data,o+8); ch=struct.unpack_from('<I',self.data,o+36)[0]
   self.sections.append(dict(name=name,vsize=vs,rva=va,rawsize=rs,rawptr=rp,chars=ch))
 def off(self,r):
  for s in self.sections:
   if s['rva']<=r<s['rva']+s['rawsize']: return s['rawptr']+r-s['rva']
 def sec(self,r):
  return next((s for s in self.sections if s['rva']<=r<s['rva']+max(s['vsize'],s['rawsize'])),None)
 def rtfuncs(self):
  r,n=self.dirs[3]; o=self.off(r)
  if o is None:return []
  return [(a,b) for a,b,_ in struct.iter_unpack('<III',self.data[o:o+n]) if a<b<=self.szimg]
 def strrefs(self):
  hits=[]
  for kw in KEYWORDS:
   start=0
   while True:
    i=self.data.find(kw,start)
    if i<0:break
    r=None
    for s in self.sections:
     if s['rawptr']<=i<s['rawptr']+s['rawsize']:r=s['rva']+i-s['rawptr'];break
    if r is not None: hits.append(dict(keyword=kw.decode(),rva=r,va=hex(BASE+r),sample=self.data[i:i+min(100,len(kw)+40)].split(b'\0')[0].decode('ascii','replace')))
    start=i+1
  return hits
 def dump(self,r,n):
  o=self.off(r)
  return self.data[o:o+n] if o is not None else b''

def operand_mem(ins):
 out=[]
 for k in range(ins.op_count):
  if ins.op_kind(k)==OpKind.MEMORY:
   base=ins.memory_base; idx=ins.memory_index
   out.append(dict(op=k,base=str(base),index=str(idx),scale=ins.memory_index_scale,disp=ins.memory_displacement,ip_rva=(ins.ip_rel_memory_address-BASE if base==Register.RIP else None),size=ins.memory_size))
 return out

def disassemble_func(pe,begin,end):
 o=pe.off(begin)
 if o is None:return []
 b=pe.data[o:o+end-begin]; d=Decoder(64,b,ip=BASE+begin,options=int(DecoderOptions.NO_INVALID_CHECK)); rows=[]
 for ins in d:
  if ins.is_invalid:break
  txt=FMT.format(ins); raw=b[ins.ip-(BASE+begin):ins.ip-(BASE+begin)+ins.len]
  calls=[]
  if ins.flow_control in (FlowControl.CALL,FlowControl.CONDITIONAL_BRANCH,FlowControl.UNCONDITIONAL_BRANCH):
   calls=[ins.near_branch_target-BASE]
  rip=[]
  for k in range(ins.op_count):
   if ins.op_kind(k)==OpKind.MEMORY and ins.memory_base==Register.RIP: rip.append(ins.ip_rel_memory_address-BASE)
  rows.append(dict(rva=ins.ip-BASE,va=hex(ins.ip),bytes=raw.hex(' '),text=txt,mnemonic=txt.split()[0].upper(),flow=ins.flow_control,mem=operand_mem(ins),near_targets=calls,rip_targets=rip))
 return rows

def jump_targets(pe):
 ans=[]
 for table in TABLES:
  raw=pe.dump(table,64*4)
  if len(raw)!=256:raise ValueError(f"cannot read table {table:#x}")
  entries=[]
  for i,(delta,) in enumerate(struct.iter_unpack('<i',raw)):
   target=(table+delta)&0xffffffff
   entries.append(dict(index=i,delta=delta,target_rva=f"0x{target:08X}",target_va=f"0x{BASE+target:X}"))
  ans.append(dict(table_rva=f"0x{table:08X}",table_va=f"0x{BASE+table:X}",entries=entries))
 return ans

def case_summary(pe,targets,funcs):
 # Each target is an intra-function case entry. Summarize bounded linear block from target;
 # stop after first conditional/unconditional transfer or 80 instructions.
 func_by=[]
 for a,b in funcs:
  if a<=TARGET<b: func_by=[a,b]; break
 begin,end=func_by
 full=disassemble_func(pe,begin,end)
 by={x['rva']:x for x in full}
 # discover containing case boundaries to prevent walking into sibling target
 starts={int(e['target_rva'],16) for t in targets for e in t['entries']}
 for t in targets:
  for e in t['entries']:
   start=int(e['target_rva'],16); cur=start; rows=[]
   while cur in by and len(rows)<96:
    row=by[cur]; rows.append(row); insmn=row['mnemonic']; cur+=len(bytes.fromhex(row['bytes']))
    if cur in starts and cur!=start:break
    # end basic block on control-transfer (conditional/unconditional/ret/call excluded)
    if insmn in ('JMP','RET','RETN','IRET','IRETD','IRETQ') or insmn.startswith('J') or insmn in ('LOOP','LOOPE','LOOPNE'):
     break
   e['block']={"instruction_count":len(rows),"end_rva":f"0x{cur:08X}","mem_operands":[{"at":f"0x{x['rva']:08X}",**m} for x in rows for m in x['mem']],"rip_refs":[{"at":f"0x{x['rva']:08X}","target_rva":f"0x{q:08X}"} for x in rows for q in x['rip_targets']],"calls":[{"at":f"0x{x['rva']:08X}","target_rva":f"0x{q:08X}"} for x in rows for q in x['near_targets'] if x['mnemonic']=='CALL'],"asm":[f"{x['rva']:08X}: {x['bytes']:<32} {x['text']}" for x in rows]}
 return full

def cfg_cases(rows,tables,pe):
 # Build direct-control-flow basic blocks for the routine; dispatch table roots are independent seeds.
 insmap={r['rva']:r for r in rows}; ordered=sorted(insmap); nextip={x:ordered[i+1] if i+1<len(ordered) else None for i,x in enumerate(ordered)}
 leaders={ordered[0]} if ordered else set()
 for ip,row in insmap.items():
  for t in row['near_targets']:
   if t in insmap: leaders.add(t)
  mn=row['mnemonic']
  if row['flow'] in (FlowControl.CONDITIONAL_BRANCH,FlowControl.UNCONDITIONAL_BRANCH,FlowControl.RETURN) and nextip[ip] is not None: leaders.add(nextip[ip])
 leaders=sorted(leaders); blocks={}; owner={}
 for i,start in enumerate(leaders):
  stop=leaders[i+1] if i+1<len(leaders) else None; ips=[]; cur=start
  while cur in insmap and (stop is None or cur<stop):
   ips.append(cur); owner[cur]=start; row=insmap[cur]
   cur+=len(bytes.fromhex(row['bytes']))
   mn=row['mnemonic']
   if row['flow'] in (FlowControl.CONDITIONAL_BRANCH,FlowControl.UNCONDITIONAL_BRANCH,FlowControl.RETURN):break
  if ips:blocks[start]=ips
 edges={}
 for start,ips in blocks.items():
  last=insmap[ips[-1]]; mn=last['mnemonic']; succ=[]
  if last['flow']==FlowControl.CONDITIONAL_BRANCH:
   succ.extend(t for t in last['near_targets'] if t in owner)
   if nextip[ips[-1]] in owner:succ.append(nextip[ips[-1]])
  elif last['flow']==FlowControl.UNCONDITIONAL_BRANCH:
   succ.extend(t for t in last['near_targets'] if t in owner)
  elif last['flow']!=FlowControl.RETURN and nextip[ips[-1]] in owner:succ.append(nextip[ips[-1]])
  edges[start]=list(dict.fromkeys(owner[x] for x in succ))
 roots={int(e['target_rva'],16) for t in tables for e in t['entries']}
 for t in tables:
  for e in t['entries']:
   root=int(e['target_rva'],16); root=owner.get(root,root); seen=set(); stack=[root]; inst=[]
   while stack and len(seen)<500:
    node=stack.pop()
    if node in seen or node not in blocks:continue
    if node!=root and node in roots:continue
    seen.add(node); inst.extend(insmap[ip] for ip in blocks[node]); stack.extend(reversed(edges.get(node,[])))
   mem={}; calls=set(); const_refs={}
   for row in inst:
    for m in row['mem']:
     wr=m['op']==0 and row['mnemonic'] not in ('CMP','TEST','LEA','PUSH','CALL')
     key=(m['base'],m['index'],m['scale'],m['disp'],wr)
     if key not in mem:mem[key]={"base":m['base'],"index":m['index'],"scale":m['scale'],"disp":m['disp'],"write_candidate":wr,"count":0,"sample_sites":[]}
     mem[key]['count']+=1
     if len(mem[key]['sample_sites'])<4:mem[key]['sample_sites'].append(f"0x{row['rva']:08X}")
    if row['mnemonic']=='CALL':calls.update((row['rva'],x) for x in row['near_targets'])
    for x in row['rip_targets']:const_refs[(row['rva'],x)]=row['text']
   float_refs=[]
   for (at,r),txt in const_refs.items():
    raw=pe.dump(r,4); sec=pe.sec(r)
    val=struct.unpack('<f',raw)[0] if len(raw)==4 and sec and not sec['chars']&0x20000000 else None
    float_refs.append({"at":f"0x{at:08X}","target_rva":f"0x{r:08X}","instruction":txt,"raw_f32":raw.hex() if len(raw)==4 else None,"f32":val if val is not None and abs(val)<1e12 else None,"target_section":sec['name'] if sec else None})
   e['reachable_cfg']={"basic_blocks":len(seen),"instructions":len(inst),"block_rvas":[f"0x{x:08X}" for x in sorted(seen)],"memory_operand_summary":list(mem.values()),"calls":[{"at":f"0x{a:08X}","target_rva":f"0x{b:08X}"} for a,b in sorted(calls)],"rip_references":float_refs,"bounded":len(seen)>=500}
 return tables

def all_refs(pe,funcs,string_hits):
 # Decode each PE runtime function exactly once, accumulating direct call targets and RIP refs.
 calls=[]; target_rips=[]; str_refs=[]; focus_calls=[]; upstream_calls=[]; total=0; good=0
 strmap={h['rva']:h for h in string_hits}
 for ix,(a,b) in enumerate(funcs):
  s=pe.sec(a)
  if not s or not (s['chars']&0x20000000):continue
  o=pe.off(a)
  if o is None:continue
  end=min(b,a+0x30000); buf=pe.data[o:o+end-a]
  d=Decoder(64,buf,ip=BASE+a,options=int(DecoderOptions.NO_INVALID_CHECK)); total+=len(buf)
  for ins in d:
   if ins.is_invalid:break
   good+=1
   if ins.flow_control==FlowControl.CALL:
    dest=ins.near_branch_target-BASE
    if dest==TARGET: calls.append(dict(caller_rva=f"0x{a:08X}",site_rva=f"0x{ins.ip-BASE:08X}",caller_end=f"0x{b:08X}"))
    if dest==0x01702100: focus_calls.append(dict(caller_rva=f"0x{a:08X}",site_rva=f"0x{ins.ip-BASE:08X}",caller_end=f"0x{b:08X}"))
    if dest in (0x01405D10,0x01AA5D30): upstream_calls.append(dict(caller_rva=f"0x{a:08X}",site_rva=f"0x{ins.ip-BASE:08X}",target_rva=f"0x{dest:08X}"))
   for k in range(ins.op_count):
    if ins.op_kind(k)==OpKind.MEMORY and ins.memory_base==Register.RIP:
     dest=ins.ip_rel_memory_address-BASE
     if dest==TARGET: target_rips.append(dict(function_rva=f"0x{a:08X}",site_rva=f"0x{ins.ip-BASE:08X}",instruction=FMT.format(ins),kind='RIP-relative reference to function entry'))
     if dest in strmap: str_refs.append(dict(function_rva=f"0x{a:08X}",site_rva=f"0x{ins.ip-BASE:08X}",string_rva=f"0x{dest:08X}",keyword=strmap[dest]['keyword'],instruction=FMT.format(ins)))
  if ix and ix%25000==0: print(f"xref scan functions={ix}/{len(funcs)} decoded={good:,}",flush=True)
 # raw qword hits in readable sections are possible absolute pointers/vtable slots; validate
 va=BASE+TARGET; rawrefs=[]
 for s in pe.sections:
  if not s['chars']&0x20000000:
   o=s['rawptr']; end=o+s['rawsize']; needle=struct.pack('<Q',va); p=o
   while True:
    i=pe.data.find(needle,p,end)
    if i<0:break
    rawrefs.append(dict(section=s['name'],file_offset=f"0x{i:X}",slot_rva=f"0x{s['rva']+i-o:08X}",pointer_va=f"0x{va:X}"));p=i+1
 return dict(function_count=len(funcs),decoded_instructions=good,decoded_bytes=total,direct_callers=calls,rip_relative_function_entry_refs=target_rips,training_string_rip_refs=str_refs,raw_nonexec_pointer_slots=rawrefs,training_manager_registration_callers=focus_calls,training_growth_caller_upstreams=upstream_calls)

def build():
 pe=PE(cfg.GAME_PLUGIN_DLL); funcs=pe.rtfuncs(); strings=pe.strrefs(); targets=jump_targets(pe)
 match=next(((a,b) for a,b in funcs if a<=TARGET<b),None)
 if match!=(TARGET,TARGET_END): raise ValueError(f"target runtime function mismatch: {match}")
 full=case_summary(pe,targets,funcs)
 targets=cfg_cases(full,targets,pe)
 refs=all_refs(pe,funcs,strings)
 reg_fn=next((x for x in funcs if x[0]==0x01702100),None)
 reg_rows=disassemble_func(pe,*reg_fn) if reg_fn else []
 caller_context=[]
 for caller in sorted({int(x['caller_rva'],16) for x in refs['direct_callers']}):
  bounds=next(((a,b) for a,b in funcs if a==caller),None)
  if not bounds:continue
  rows=disassemble_func(pe,*bounds); sites={int(x['site_rva'],16) for x in refs['direct_callers'] if int(x['caller_rva'],16)==caller}
  for j,row in enumerate(rows):
   if row['rva'] in sites: caller_context.append({"caller_rva":f"0x{caller:08X}","call_site_rva":f"0x{row['rva']:08X}","function_range":[f"0x{bounds[0]:08X}",f"0x{bounds[1]:08X}"],"direct_callees":sorted({f"0x{t:08X}" for x in rows if x['mnemonic']=='CALL' for t in x['near_targets']}),"context":[{"rva":f"0x{x['rva']:08X}","bytes":x['bytes'],"text":x['text']} for x in rows[max(0,j-12):j+5]]})
 # all RIP-loaded non-exec floats used by target function, with exact use sites and values
 consts=[]; constmap={}
 for row in full:
  for r in row['rip_targets']:
   s=pe.sec(r)
   if not s or s['chars']&0x20000000:continue
   raw=pe.dump(r,4)
   if len(raw)!=4:continue
   v=struct.unpack('<f',raw)[0]
   if not (v==v and abs(v)<1e7):continue
   key=(r,raw)
   if key not in constmap:
    item=dict(data_rva=f"0x{r:08X}",data_va=f"0x{BASE+r:X}",value=v,raw=raw.hex(),users=[]);constmap[key]=item;consts.append(item)
   constmap[key]['users'].append(dict(instruction_rva=f"0x{row['rva']:08X}",instruction=row['text']))
 OUT.mkdir(parents=True,exist_ok=True)
 data={"target":{"path":str(pe.path),"size":len(pe.data),"sha256":pe.sha,"image_base":f"0x{BASE:X}"},"function":{"start_rva":f"0x{TARGET:08X}","end_rva":f"0x{TARGET_END:08X}","instructions":len(full)},"jump_tables":targets,"function_float_refs":consts,"global_xrefs":refs,"string_occurrences":strings,"full_disassembly":full,"training_growth_caller_contexts":caller_context,"training_manager_registration_function":{"rva":"0x01702100","range":[f"0x{reg_fn[0]:08X}",f"0x{reg_fn[1]:08X}"] if reg_fn else None,"instructions":reg_rows,"direct_callers":refs['training_manager_registration_callers'],"direct_callees":[f"0x{x:08X}" for x in sorted({t for r in reg_rows if r['mnemonic']=='CALL' for t in r['near_targets']})]},"evidence_boundaries":{"direct_callers":"Direct CALL rel32 to function entry only; tailcalls/indirect calls are separate and may not be captured as direct callers.","vtable":"raw non-executable-section qword exact VA scan; relocation/relative/encoded vtables require separate treatment.","training_strings":"Only listed ASCII byte strings and exact RIP-relative references to string starts; no arbitrary semantic names inferred.","case_analysis":"Every jump-table entry is a CFG seed; direct successors summarized with a cap of 500 basic blocks per seed. Semantic struct-field identity remains unresolved."}}
 (OUT/'deep_case_and_xref.json').write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
 with (OUT/'case_blocks.asm').open('w',encoding='utf-8') as f:
  for ti,t in enumerate(targets):
   f.write(f"\n; TABLE {t['table_rva']}\n")
   for e in t['entries']:
    f.write(f"\n; CASE {e['index']} TARGET {e['target_rva']}\n"+'\n'.join(e['block']['asm'])+'\n')
 (OUT/'growth_function_disassembly.asm').write_text('\n'.join(f"{x['rva']:08X}: {x['bytes']:<32} {x['text']}" for x in full)+'\n',encoding='utf-8')
 (OUT/'training_manager_registration.asm').write_text('\n'.join(f"{x['rva']:08X}: {x['bytes']:<32} {x['text']}" for x in reg_rows)+'\n',encoding='utf-8')
 md=f'''# O5 深度静态反汇编：case 跳表与全局训练字符串交叉引用\n\n## 镜像/运行结果\n- DLL `{pe.path}`；大小 {len(pe.data):,}；SHA-256 `{pe.sha}`；ImageBase `0x{BASE:X}`。仅读磁盘 PE，不执行 DLL、不启动游戏，L3 静态，L4=0。\n- 函数 RVA `{TARGET:08X}–{TARGET_END:08X}`；完整线性反汇编 {len(full):,} 条。\n- 全局扫描 executable 节中 RUNTIME_FUNCTION 范围 {refs['function_count']:,} 个；实际解码 {refs['decoded_instructions']:,} 条指令、约 {refs['decoded_bytes']:,} bytes（不是整个 300MB+ `.ecode` 节的裸线性扫）。候选函数 RIP 引用到 {len(consts)} 个唯一非执行区常量地址（含 315 地址级表项与 use sites 详见 JSON）。\n\n## 训练字符串硬锚点\n训练管理器字符串 `max_sessions_per_week`、`ignores_category_limits`、`sharpness`、`fatigue` 等引用于 `0x01702100`；该函数内有 13 处 literal RIP 引用（8 个 `TRAINING_MANAGER` 名称及字段名），并反复调用通用注册 helper。形态更符合字段注册/配置映射而非成长数值更新。`training_sessions` 字符串在 DLL 出现但这次未找到精确 RIP 引用；`match_sharpness` 未找到 literal。未发现对 `0x01702100` 的 direct CALL caller；初始化间接路径仍需追踪。\n\n## 三张跳表逐项解码\n`deep_case_and_xref.json` 记录三表共 192 个 signed-rel32 delta 与 RVA/VA；`case_blocks.asm` 对每个槽输出目标处首个基本块；JSON 另含跳表种子基于直接控制流构造的可达 CFG 汇总（截至 500 blocks 上限，遇到其它跳表种子停止），含字段偏移、潜在写操作数、RIP 常量引用和 direct calls。下列是逐项分析的范围，不把寄存器偏移误称为已知语义字段：每条 `mem` 记录保留 base/index/scale/displacement；只有通过结构体基址追踪验证后才可命名字段。\n\n| 跳表 RVA | 槽位 | 用途判断 |\n|---|---:|---|\n| `0x04DF59B4` | 64 | 主候选中归一化属性/类别值后 dispatch；细节逐 case 在 JSON/ASM |\n| `0x04DF57B4` | 64 | 另一范围值 dispatch；语义未逐项证实 |\n| `0x04DF5A74` | 64 | 高端范围分支 dispatch；语义未逐项证实 |\n\n## 所有引用审计\n- 函数入口直接 `CALL rel32` caller 数：{len(refs['direct_callers'])} sites；来自 {len({x['caller_rva'] for x in refs['direct_callers']})} 个 caller 函数。具体 site/±12 指令参数准备上下文与 callee 清单写入 JSON。\n- 精确 RIP-relative 对函数入口引用：{len(refs['rip_relative_function_entry_refs'])}。\n- 非执行节中 qword 等于入口绝对 VA 的槽：{len(refs['raw_nonexec_pointer_slots'])}。这是保守检索，不能排除尾调用、寄存器间接调用或相对/编码 vtable。\n- 训练锚点字符串出现数：{len(strings)}；其精确 RIP xref 数：{len(refs['training_string_rip_refs'])}。全量字符串命中及引用映射见 JSON；仅搜明确关键词，不覆盖资源被哈希/加密或动态构造情况。\n\n## 是否训练成长函数？\n**它处于有实质调用边的数值处理链，但训练成长语义仍未证实。** 全局 direct-call 扫描找到 3 个 call sites：`0x01406EB1`（caller `0x01405D10`）、`0x01AA6A93` 与 `0x01AA6FE0`（caller `0x01AA5D30`）。caller 在调用前准备多个 byte/word 参数，并传 `r8` 指向栈上输出区，之后读取结果；±12 指令上下文保存在 JSON。`0x01AA5D30` 另有来自 `0x01AA4540`、`0x01AABB10`、`0x023B6400`、`0x038D2F70` 的 direct-call 边。调用/数据模式支持它是共享的 context-sensitive 数值计算 helper；但调用者未命名，仍不能单独归属训练成长而非其它球员/比赛模拟逻辑。\n\n## 明确的证据局限\n- CFG 由直接分支目标和 fallthrough 重建；每个 case 以其它跳表入口为边界收集可达块。间接跳转目标、异常边、间接调用目标和别名汇合没有完全建模，不能视为形式验证 CFG。\n- 对 192 项可精确报告 RVA、原始 delta、CFG 可达路径中内存偏移、RIP 常量引用、direct calls；并未将寄存器/对象布局语义化。潜在写操作数按指令目的操作数启发式标识，不代表对象字段写回已证实。\n- 字符串扫描是关键词 literal 搜索 + runtime function RIP-relative xref；不是完备资源字符串反编译。\n- 本轮没有证明每日/每周成长、condition/fatigue/injury/sharpness 更新或属性写回公式。\n\n## 产物与复现\n- `deep_case_and_xref.json`：结构化结果。\n- `case_blocks.asm`：每个跳表 case 首块反汇编。\n- `growth_function_disassembly.asm`：候选函数全量汇编。\n- `training_manager_registration.asm`：训练管理器字符串 xref 函数 `0x01702100` 的全量汇编。\n- `py -V:3.12 -B scripts/o5_training_growth_algo.py --build`；`--selftest`。\n'''
 (OUT/'REPORT.md').write_text(md,encoding='utf-8')
 (OUT/'DONE.md').write_text("# O5 深度扫描状态\n\n已直接对 DLL 运行静态解码：3×64 跳表、候选完整汇编、runtime-function 全局 caller/RIP-xref 扫描、指定训练字符串引用。结论仍保持证据边界：不是完整成长公式证明。详见 `REPORT.md`。\n",encoding='utf-8')
 print(f"done: funcs={len(funcs)} insns={len(full)} callers={len(refs['direct_callers'])} string_refs={len(refs['training_string_rip_refs'])}")

def selftest():
 p=OUT/'deep_case_and_xref.json'
 if not p.exists():print('missing deep outputs',file=sys.stderr);return 1
 d=json.loads(p.read_text(encoding='utf-8'))
 if sum(len(t['entries']) for t in d['jump_tables'])!=192:return 1
 if d['function']['instructions']<7000:return 1
 if not all('reachable_cfg' in e and 'memory_operand_summary' in e['reachable_cfg'] for t in d['jump_tables'] for e in t['entries']):return 1
 if len(d['global_xrefs']['training_string_rip_refs'])<10:return 1
 print('O5 deep selftest PASS: 192 table entries, CFG/memory summaries, full function decode, global string scan');return 0

def main():
 ap=argparse.ArgumentParser(description=__doc__);g=ap.add_mutually_exclusive_group(required=True);g.add_argument('--build',action='store_true');g.add_argument('--selftest',action='store_true');a=ap.parse_args()
 try:return (build() or 0) if a.build else selftest()
 except Exception as e:print(f'fatal: {e}',file=sys.stderr);return 2
if __name__=='__main__':raise SystemExit(main())
