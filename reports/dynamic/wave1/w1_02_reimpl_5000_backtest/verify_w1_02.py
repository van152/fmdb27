#!/usr/bin/env python3
"""Fail-closed audit for Wave1 evidence. Reads immutable input corpus; writes only verification.json."""
import json, math, statistics, hashlib
from pathlib import Path
import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_64
ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parent
CAP=ROOT/'captures/wave1'
LEG=ROOT/'legacy_mirror/fm27game/tracks/t37_large_sample_backtest_all_reimpl/out'

def load(name): return json.loads((CAP/name).read_text(encoding='utf-8'))
def stats(vals):
    vals=list(vals)
    return {'N':len(vals),'mean':statistics.mean(vals) if vals else None,'min':min(vals) if vals else None,'max':max(vals) if vals else None}
players=load('players_corpus_all.json'); live=load('live_players_native_ca_oracle_2000.json'); native=load('native_oracles_wave1.json')
clubs=load('clubs_corpus_5000.json'); staff=load('staff_live_3000.json')
pe=pefile.PE(str(ROOT/'bin/game_plugin.dll')); raw=pe.__data__; md=Cs(CS_ARCH_X86,CS_MODE_64)
def disasm(rva, maxbytes=30000):
    off=pe.get_offset_from_rva(rva); rows=[]
    for i in md.disasm(raw[off:off+maxbytes],rva):
        rows.append({'rva':hex(i.address),'mnemonic':i.mnemonic,'op_str':i.op_str})
        if i.mnemonic=='ret': break
    return rows
rows=live['rows']; player_by_uid={p['uid']:p for p in players['players']}; uid_counts={u:sum(r['uid']==u for r in rows) for u in {r['uid'] for r in rows}}
linked=[(r,player_by_uid[r['uid']]) for r in rows if r['uid'] in player_by_uid]
ca_delta=[r['native_0x017590D0_rca']-r['stored_ca'] for r in rows]
best_delta=[r['native_0x0175CC50_best_rca']-r['stored_ca'] for r in rows]
synthetic=native['ca_solver_0x017590D0_synthetic']; penalty=native['pos_slot_penalty_0x0175C030']
mods=sorted(LEG.glob('reimpl_*.py'))
module_rows=[]
for f in mods:
    text=f.read_text(encoding='utf-8',errors='replace')
    module_rows.append({'module':f.name,'classification':'仅静态/动态情境不可由当前快照核验','evidence':'[待Wave2/3动态Hook]','source_lines':len(text.splitlines()),'live_backtest':None,'reason':'当前快照没有该模块输出所需的配对真值/触发态；未把静态或合成数据伪称实机回测'})
result={
 'evidence_level':'fail-closed; oracle rows are direct capture records; disassembly is static evidence',
 'inputs':{'players':players['count'],'clubs':clubs.get('count',len(clubs.get('clubs',[]))),'staff':staff.get('count',len(staff.get('staff',[]))),'native_player_oracle':live['count'],'synthetic_ca_oracle':len(synthetic),'position_oracle':len(penalty)},
 'live_oracle_linkage':{'uid_unique_count':len(uid_counts),'duplicate_uid_count':sum(n>1 for n in uid_counts.values()),'uid_join_matches_non_unique':len(linked),'native_590d0_rca_minus_row_stored_ca':stats(ca_delta),'native_5cc50_best_rca_minus_row_stored_ca':stats(best_delta),'first_rows':[{'uid':r['uid'],'stored_ca':r['stored_ca'],'best_pos_idx':r['best_pos_idx'],'590d0':r['native_0x017590D0_rca'],'5cc50':r['native_0x0175CC50_best_rca']} for r in rows[:8]],'interpretation':'同一 UID 在 oracle 中重复出现，禁止按 UID 与 corpus 首条记录作一对一连接。字段比较使用 oracle 行内 stored_ca；5CC50 数值呈打包编码形态，但语义需由调用点及返回路径进一步确认。'},
 'synthetic_oracles':{'pos_penalty_record_count':len(penalty),'ca_record_count':len(synthetic),'ca_return_value_stats':stats(x['native_rca'] for x in synthetic),'penalty_stats':stats(x['penalty'] for x in penalty),'position_penalty_exact_records':len(penalty)},
 'static_disassembly':{'dll_sha256':hashlib.sha256((ROOT/'bin/game_plugin.dll').read_bytes()).hexdigest(),'image_base':hex(pe.OPTIONAL_HEADER.ImageBase),'functions':{hex(r):disasm(r) for r in (0x17590d0,0x175cc50,0x175c030)}},
 'legacy_modules':{'count':len(mods),'entries':module_rows},
 'metrics_policy':'只对存在逐样本配对预测值与真值的项计算误差；未配对模块 MAE/RMSE/max_abs_err/within_1pct 均为 null，不以模块文件存在冒充回测。'
}
(OUT/'verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps({'players':players['count'],'clubs':result['inputs']['clubs'],'staff':result['inputs']['staff'],'linked_native':len(linked),'legacy_modules':len(mods),'verification':str(OUT/'verification.json')},ensure_ascii=False))
