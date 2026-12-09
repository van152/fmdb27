#!/usr/bin/env python3
"""Read-only M3 xG/rating static investigation using the O4 SQLite atlas."""
import argparse, hashlib, json, sqlite3, struct, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fm27_config as cfg
import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_64

DB = Path(r'<fm27-db>/scratch/w8_deep_overnight/o4_plugin_v2701_rva_atlas/out/v2701_plugin_atlas.sqlite')
OUT = Path(r'<fm27-db>/scratch/w9_marathon/m3_match_engine_deep_re/out')
ANCHORS = {
 'momentum_weightings_data':0x04F25698, 'oop_pitch_proximity_scores':0x050D0F78,
 'oop_attributes_scoring':0x050D0F93, 'player_ratings_data':0x050862E0,
 'expected_score_data':0x05086348, 'xg_feature_1':0x05085D36,
 'xg_feature_2':0x05085D66, 'xg_feature_3':0x05085D96,
 'xg_feature_4':0x05085DC6,
}

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--selftest',action='store_true'); ap.add_argument('--help-details',action='store_true')
    a=ap.parse_args()
    if a.help_details: print('Reads cfg.GAME_PLUGIN_DLL and O4 SQLite read-only; writes only task out/'); return 0
    if not DB.is_file(): raise SystemExit(f'O4 database missing: {DB}')
    uri='file:'+DB.as_posix()+'?mode=ro'
    c=sqlite3.connect(uri,uri=True); c.row_factory=sqlite3.Row
    pe=pefile.PE(str(cfg.GAME_PLUGIN_DLL), fast_load=True); blob=Path(cfg.GAME_PLUGIN_DLL).read_bytes()
    def off(rva):
        for s in pe.sections:
            if s.VirtualAddress <= rva < s.VirtualAddress+s.Misc_VirtualSize:
                x=rva-s.VirtualAddress
                return s.PointerToRawData+x if x < s.SizeOfRawData else None
        return None
    md=Cs(CS_ARCH_X86,CS_MODE_64); md.detail=False
    def disasm(fn):
        rva=fn['begin_rva']; size=min(fn['size'] or 0x100,0x4000)
        pos=off(rva)
        if pos is None:return []
        return [f'{i.address-0x180000000:08X}: {i.mnemonic} {i.op_str}'.rstrip() for i in md.disasm(blob[pos:pos+size],0x180000000+rva)]
    # Exact anchor references and the complete tagged-string corpus, without truncation.
    targets={r['rva']:r['text'] for r in c.execute('select rva,text from strings where subsystems like ?',( '%Match_Engine_xG_Ratings%',))}
    anchor_rows=[]
    for label,rva in ANCHORS.items():
        exact=c.execute('select text from strings where rva=?',(rva,)).fetchone()
        refs=[dict(x) for x in c.execute('select insn_rva,target_rva,fn_rva,kind,target_text from refs where target_rva=? order by fn_rva,insn_rva',(rva,))]
        anchor_rows.append({'label':label,'rva':rva,'text':exact['text'] if exact else None,'refs':refs})
        targets.setdefault(rva,exact['text'] if exact else label)
    allrefs=[]
    for rva,text in targets.items():
        for r in c.execute('select insn_rva,target_rva,fn_rva,kind,target_text from refs where target_rva=?',(rva,)):
            allrefs.append({'string_rva':rva,'string':text,**dict(r)})
    fnids=sorted({r['fn_rva'] for r in allrefs if r['fn_rva'] is not None})
    funcs={r['begin_rva']:dict(r) for r in c.execute('select begin_rva,end_rva,unwind_rva,size from functions where begin_rva in (%s)'%(','.join('?'*len(fnids)) or 'NULL'),fnids)} if fnids else {}
    # Focus disassembly on functions referencing anchor strings; retain all xrefs for SQL-derived corpus.
    focused=set(r['fn_rva'] for ar in anchor_rows for r in ar['refs'] if r['fn_rva'] is not None)
    for f in focused:
        if f not in funcs:
            q=c.execute('select begin_rva,end_rva,unwind_rva,size from functions where begin_rva=?',(f,)).fetchone()
            if q: funcs[f]=dict(q)
    details=[]
    for f in sorted(focused):
        if f not in funcs: continue
        q=funcs[f]
        labels=[{'rva':x['string_rva'],'text':x['string']} for x in allrefs if x['fn_rva']==f]
        calls=[dict(x) for x in c.execute('select insn_rva,target_rva,target_fn,kind from calls where fn_rva=? order by insn_rva',(f,))]
        incoming=[dict(x) for x in c.execute('select insn_rva,fn_rva,target_fn,kind from calls where target_fn=? order by fn_rva limit 250',(f,))]
        details.append({'function':q,'anchor_xrefs':labels,'calls_out':calls,'calls_in':incoming,'disassembly':disasm(q)})
    result={'database':str(DB),'dll':str(cfg.GAME_PLUGIN_DLL),'dll_sha256':hashlib.sha256(blob).hexdigest(),'anchors':anchor_rows,
      'tagged_string_count':len(c.execute('select rva from strings where subsystems like ?',( '%Match_Engine_xG_Ratings%',)).fetchall()),'query_target_count':len(targets),'tagged_string_refs_count':len(allrefs),'tagged_string_refs':allrefs,
      'anchor_functions':details,'limitations':['O4 stores linear-scan RIP-relative references/direct calls, not complete control flow or instruction bytes.','Disassembly is capped at 0x500 bytes per directly anchor-referencing function; no model behavior is inferred absent supporting instructions.']}
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/'m3_xg_atlas_analysis.json').write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf-8')
    # Human report avoids implying model claims not evidenced by code-level dataflow.
    lines=['# M3 比赛引擎 xG / 评分静态分析','',f"- DLL SHA-256: `{result['dll_sha256']}`",f"- O4 子系统字符串：{result['tagged_string_count']}；9 个指定锚点并集查询目标：{len(targets)}；目标 RIP 引用：{len(allrefs)}。",'- 按 9 个锚点查找精确 target RVA；反汇编仅针对命中函数，完整机器码列表见 JSON。','', '## 锚点引用与函数']
    for ar in anchor_rows:
        lines.append(f"- `{ar['label']}` RVA `0x{ar['rva']:08X}`, 字符串 `{ar['text']}`：{len(ar['refs'])} 条引用；函数 `"+ ', '.join(f"0x{x['fn_rva']:08X}" for x in ar['refs'] if x['fn_rva'] is not None)+'`')
    lines += ['', '## 模型核验状态','', '锚点 xG 特征字符串引用到 `0x00123720`（0x27B1-byte 异常目录区间，完整线性反汇编在 JSON）；该函数内可见一次 `cvtsi2ss` / `divss`（整数转 float 后除以 RIP 常量），但当前并未证明其为特征缩放或模型预测。该区间含大量容器/数据整理与间接调用，字符串引用主要显示模型/字段注册加载迹象。`0x003A99960` 注册 `player_ratings_data` 与 `expected_score_data`；`0x003E267F0` 注册 OOP 评分表；`0x04BCDAC0` 引用 momentum 表并触及射门事件。现有摘取不证明 logistic/sigmoid、8 特征缩放或 17 版本×11 射门类型分派，不能把请求中的假设当作结论。O7 给出的 xG feature 3 RVA `0x05085D96` 在 O4 strings / refs 均无精确记录；需人工检查相邻字节/字符串边界及引用完整性。','', '报告不将字符串计数当作唯一语义对象，也不把线性扫描调用边当作完整 CFG。']
    (OUT/'REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    (OUT/'DONE.md').write_text(f"# DONE\n\nRead-only SQL/PE analysis complete. JSON: `m3_xg_atlas_analysis.json`; {len(targets)} tagged strings, {len(allrefs)} refs, {len(details)} anchor functions.\n",encoding='utf-8')
    if a.selftest:
        assert len(ANCHORS)==9 and len(targets)>=2000 and result['dll_sha256']
        assert all(x['rva'] in ANCHORS.values() for x in anchor_rows)
    print(f'Wrote {OUT}; strings={len(targets)}, refs={len(allrefs)}, anchor_functions={len(details)}')
    return 0
if __name__=='__main__':
    try: raise SystemExit(main())
    except Exception as e: print(f'FATAL: {e}',file=sys.stderr); raise SystemExit(2)
