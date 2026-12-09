#!/usr/bin/env python3
"""机器盘点旧轨道并生成/校验 W1-01 权威目录；仅读取 legacy 镜像。"""
from pathlib import Path
import json, re, sys

ROOT = Path(__file__).resolve().parents[2]
TRACKS = ROOT / 'legacy_mirror' / 'fm27game' / 'tracks'
REPORTS = ROOT / 'legacy_mirror' / 'fm27game' / 'reports'
OUT = Path(__file__).resolve().parent
OUT.mkdir(parents=True, exist_ok=True)

DOMAIN_RULES = [
 ('ca_rca_attributes', r'ca|rca|attribute|weak.?foot|retrain'),
 ('training_growth_retraining', r'train|growth|progress|mentoring|youth|newgen'),
 ('match_engine_me_qme', r'match|\bme\b|qme|physics|duel|goalkeeper|kinematic|momentum|simatch'),
 ('tactics_roles_oi', r'tactic|role|\boi\b|counter|team.?talk|ppm|trait|setpiece|captain|shout'),
 ('transfer_valuation_contracts', r'transfer|valuation|contract|loan|agent|market|permit'),
 ('finance_board_reputation', r'financ|ffp|board|owner|reputation|attendance|stadium|commercial|career'),
 ('scouting_stars_youth', r'scout|star|rating|intake|\bpa\b'),
 ('medical_injury_condition', r'medical|injur|condition|fatigue|stamina|recovery|staff'),
 ('social_talk_promises', r'morale|promise|dynamics|hierarch|personality|consistency|discipline|press|media|cohesion'),
 ('competition_referee_var', r'competition|scheduler|rule|referee|var|offside|foul|award|international|weather'),
 ('engine_base_singletons_pools_il2cpp', r'il2cpp|unity|asset|media|language|database|db2700|\bdb\b|plugin|assembly|binary|format|save|runtime|blackbox|typetree|enum|pool|singleton|aob|bridge|symbol|weight|engine.?tail|repo.?final|live.?match')]
def domain(slug):
    for d, pat in DOMAIN_RULES:
        if re.search(pat, slug, re.I): return d
    return 'engine_base_singletons_pools_il2cpp'
def rel(p): return p.relative_to(ROOT).as_posix()
def loadjson(p):
    try: return json.loads(p.read_text(encoding='utf-8-sig'))
    except Exception as e: return {'_parse_error': str(e)}

def main():
    dirs = sorted((p for p in TRACKS.iterdir() if p.is_dir()), key=lambda p:p.name.lower())
    records=[]; track_stats=[]; missing=[]; rva_re=re.compile(r'\b(?:RVA\s*[:=]?\s*)?(0x[0-9a-fA-F]{5,8})\b')
    for d in dirs:
        files=[p for p in d.rglob('*') if p.is_file()]
        names={p.name for p in files}
        artifact={k: sorted(rel(p) for p in files if p.name==k) for k in ('REPORT.md','DONE.md','verify_result.json')}
        reimpl=sorted(rel(p) for p in files if p.name.startswith('reimpl_') and p.suffix=='.py')
        for key in ('REPORT.md','DONE.md'):
            if not artifact[key]: missing.append(f'{d.name}:{key}')
        report='\n'.join(p.read_text(encoding='utf-8',errors='ignore') for p in files if p.name in ('REPORT.md','DONE.md'))
        rvas=sorted(set(x.upper() for x in rva_re.findall(report)))
        # Status denotes the strongest defensible status of this catalog item, not the wording of legacy DONE files.
        evidence='L3_STATIC_PARTIAL'
        conflict=[]; recipe='将来如需闭环，需固定存档/对象身份、记录输入输出并对候选原生路径做动态差分；当前旧镜像未提供可复核触发细节。'
        s=d.name.lower()
        if 'role_registry' in s:
            evidence='DISPROVEN_LEGACY'; conflict=['T28 的 539-entry 旧口径被 T37 识别为错误指针数组解释；一个历史快照按 0x58 stride 重算为 23 条，不可推广为固定全局规模。']; recipe='在角色/职责 UI 与比赛角色读取路径分别枚举注册项，记录对象数、有效项数及消费者索引；按 T37 报告列出的差异复测。'
        elif 'ppm' in s or 'traits_personality' in s:
            evidence='DISPROVEN_LEGACY'; conflict=['T27 的 12/13 互斥规则旧说法遭 T36/T37 反例挑战；逐消费者约束不能等价为全局互斥表。']; recipe='对每个争议 PPM 组合构造有/无对照球员，在各消费者场景采集分支命中与输出；验证反例覆盖后再定规则。'
        elif 'valuation' in s or 'transfer_value' in s:
            evidence='DISPROVEN_LEGACY'; conflict=['较早估值闭环宣称与后续报告中的约 4.7M MAE 及 T37 closure 复核并存；样本/口径不一致，不能继承 100% 宣称。']; recipe='按 T37 验证样本口径重跑估值输出，分年龄/合同/声望切片报告 MAE、最大误差和样本数；未知原生输入需动态采集。'
        elif 'contract' in s:
            evidence='NEEDS_WAVE2_MATCH'; conflict=['旧报告提及合同 vtable/对象偏移错位风险；未由台账统一裁定。']; recipe='对真实合同对象先验证动态类型/vtable 与字段偏移，再对谈判阶段前后对象做差分；禁止复用未确认偏移。'
        elif d.name.startswith('t37_'):
            evidence='L3_STATIC_PARTIAL'; recipe='先复跑本轨 verify_result 所指验证，再用新鲜实机观测独立复现；静态/模拟回测不得标为 L4。'
        record={'domain':domain(d.name),'topic':d.name,'tracks_involved':[d.name],'evidence_level':evidence,'key_rvas':rvas,'verified_formulas':[], 'known_conflicts_with_legacy':conflict,'next_dynamic_recipe':recipe,'source_artifacts':artifact,'reimplementation_scripts':reimpl}
        records.append(record)
        track_stats.append({'track':d.name,'file_count':len(files),'report_count':len(artifact['REPORT.md']),'done_count':len(artifact['DONE.md']),'verify_result_count':len(artifact['verify_result.json']),'reimpl_count':len(reimpl)})
    audit_path=REPORTS/'T25_T36_UNIFIED_REGRESSION_AUDIT.json'; old=loadjson(audit_path)
    audit_tracks=old.get('tracks',[]) if isinstance(old,dict) else []
    audit_ids=[x.get('track') for x in audit_tracks if isinstance(x,dict)]
    audit_missing=sorted(set(audit_ids)-{d.name for d in dirs})
    coverage_missing=sorted({d.name for d in dirs}-{r['topic'] for r in records})
    by_domain={}
    for r in records: by_domain[r['domain']]=by_domain.get(r['domain'],0)+1
    catalog={'schema_version':'1.0','purpose':'旧项目轨道历史归档；状态为本目录审计判断，非旧报告原文照搬。','source_root':'legacy_mirror/fm27game','track_directory_count':len(dirs),'domain_counts':by_domain,'tracks':records,'legacy_audit_reconciliation':{'T25_T36_audit_track_count':len(audit_ids),'T25_T36_audit_totals':old.get('totals',{}),'audit_track_ids_missing_from_mirror':audit_missing,'note':'87 是旧 T25–T36 审计快照的轨数；当前镜像目录含更早轨与新增 T37，不能把 87 当全库轨数。'}}
    (OUT/'CANONICAL_CATALOG.json').write_text(json.dumps(catalog,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    errors=[]
    if coverage_missing: errors.append('coverage_missing:'+','.join(coverage_missing))
    if audit_missing: errors.append('audit_refs_missing:'+','.join(audit_missing))
    if len(records)!=len(dirs): errors.append('record_count_mismatch')
    if sum(by_domain.values())!=len(dirs): errors.append('domain_totals_mismatch')
    for r in records:
        if not r['tracks_involved'] or any(t not in {d.name for d in dirs} for t in r['tracks_involved']): errors.append('dangling:'+r['topic'])
        if r['evidence_level'] not in {'L4_DYNAMIC_CLOSED','L3_STATIC_PARTIAL','DISPROVEN_LEGACY','NEEDS_WAVE2_MATCH','NEEDS_WAVE3_MULTIDAY'}: errors.append('bad_evidence:'+r['topic'])
    result={'passed':not errors,'errors':errors,'track_directory_count':len(dirs),'catalog_record_count':len(records),'tracks_with_report':sum(x['report_count']>0 for x in track_stats),'tracks_with_done':sum(x['done_count']>0 for x in track_stats),'tracks_with_verify_result':sum(x['verify_result_count']>0 for x in track_stats),'tracks_with_reimpl':sum(x['reimpl_count']>0 for x in track_stats),'missing_report_or_done':missing,'domain_counts':by_domain,'T25_T36_legacy_audit_track_count':len(audit_ids),'T25_T36_audit_tracks_missing_from_mirror':audit_missing,'verification_scope':'文件/引用/目录计数机器校验；不验证旧公式正确性，不代表任何动态实机闭环。'}
    (OUT/'verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return 0 if not errors else 1
if __name__=='__main__': sys.exit(main())
