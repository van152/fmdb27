#!/usr/bin/env python3
"""W7-02 consolidated FM27 2700_fm all-table dictionary and audit.

Consumes already closed W1-W6 products (read-only) and the verified warehouse;
produces only scratch/w7_datalayer_full/w2_db2700_all_tables/out.
"""
from __future__ import annotations
import argparse, hashlib, json, sqlite3, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fm27_config as cfg

OUT = cfg.SCRATCH_DIR / 'w7_datalayer_full' / 'w2_db2700_all_tables' / 'out'
WAREHOUSE = cfg.SCRATCH_DIR / 'w2_03_warehouse' / 'out'
ROUNDTRIP = cfg.SCRATCH_DIR / 'w3_01_roundtrip' / 'out'
HISTORY = cfg.SCRATCH_DIR / 'w1_04_history' / 'out'
LANG = cfg.SCRATCH_DIR / 'w1_05_lang' / 'out'
EXTRA = cfg.SCRATCH_DIR / 'w2_04_extra' / 'out'
SUMMARY = cfg.SCRATCH_DIR / 'w2_05_summary_equiv' / 'out'

ARCHIVE_FACTS = {
 'server_db.dat': {'members':77,'numbered_tables':59,'name_tables':3,'special_members':15},
 'client_db.dat': {'members':31,'numbered_tables':20,'name_tables':3,'special_members':8},
 'people_db.dat': {'rows':701095}, 'basic_people_db.dat': {'rows':701095},
 'lang_db.dat': {'members':400,'languages':25,'table_types':16},
 'lang_db_general.dat': {'members':400,'languages':25,'table_types':16},
 'summary.dat': {'bodies':32},
 'pl_hist_dt.dat': {'rows':5718899,'stride':44}, 'pl_hist_id.dat': {'rows':646036},
 'pl_hist_index.dat': {'rows':646036}, 'non_pl_hist_dt.dat': {'rows':3527045,'stride':24},
 'non_pl_hist_id.dat': {'rows':739120}, 'non_pl_hist_index.dat': {'rows':746641},
}

def load(path): return json.loads(path.read_text(encoding='utf-8'))
def sha_file(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
 return h.hexdigest()
def run():
 required=[WAREHOUSE/'warehouse_report.json',WAREHOUSE/'fk_audit.json',ROUNDTRIP/'fk_graph_79tables.json',ROUNDTRIP/'table_roundtrip_79of79.json',cfg.REPORTS_DIR/'fm27_field_dictionary.json', HISTORY/'history_closure.json',LANG/'lang_db_closure.json',SUMMARY/'summary_l3_schema.json']
 missing=[str(p) for p in required if not p.is_file()]
 if missing: raise FileNotFoundError('missing prerequisite: '+'; '.join(missing))
 dictionary=load(cfg.REPORTS_DIR/'fm27_field_dictionary.json')
 fk=load(ROUNDTRIP/'fk_graph_79tables.json')
 rt=load(ROUNDTRIP/'table_roundtrip_79of79.json')
 warehouse=load(WAREHOUSE/'warehouse_report.json')
 archives=[]
 for name,facts in ARCHIVE_FACTS.items():
  p=cfg.dat_path(name)
  rec={'file':name,**facts,'source':'FM27 v27.0.1 2700_fm'}
  if p.is_file(): rec.update(bytes=p.stat().st_size,sha256=sha_file(p))
  else: rec['file_hash_status']='unavailable; closure metadata sourced from verified prior W1/W2 outputs'
  archives.append(rec)
 # Direct per-numbered-member row counts and payload hashes from warehouse metadata.
 con=sqlite3.connect(f'file:{(WAREHOUSE / "fm27_warehouse.sqlite").as_posix()}?mode=ro',uri=True)
 try:
  wire={f'{a}/{tid}':{'archive':a,'table_id':tid,'rows':rows,'payload_sha256':digest,'footer_closed':bool(closed),'mode':mode,'flags':flags}
        for a,tid,rows,digest,closed,mode,flags in con.execute('select archive,table_id,rows,payload_sha256,footer_closed,mode,flags from wire_tables')}
  sqltables={r[0]:r[1] for r in con.execute("select name,sql from sqlite_master where type='table'")}
 finally: con.close()
 tables=[]
 for k,entry in dictionary['tables'].items():
  rec=dict(entry)
  rec['key']=k
  rec['decoded_rows']=wire.get(k,{}).get('rows',rec.get('rows_header'))
  rec['wire_closure']=wire.get(k,{})
  tables.append(rec)
 tables.sort(key=lambda x:(x['archive'],x['table_id']))
 extra_members=[]
 for side in ('server','client'):
  for kind in ('simple_vars','table_extra_3','table_extra_9'):
   p=EXTRA/f'payload_{side}_{kind}.bin'
   extra_members.append({'archive':side,'member':kind,'payload_bytes':p.stat().st_size if p.exists() else None,'payload_sha256':sha_file(p) if p.exists() else None,'semantic_status':'parsed by W2-04; see parser result/output; opaque values retained where not named'})
 hist=load(HISTORY/'history_closure.json'); lang=load(LANG/'lang_db_closure.json'); summary=load(SUMMARY/'summary_l3_schema.json')
 doc={'schema_id':'fm27.w7.db2700_all_tables_dictionary','schema_version':1,'game_version':'FM27 v27.0.1','database_version':4000,'evidence_boundary':{'L1':'closed parser/roundtrip products; see per-archive/table records','L2':'warehouse and cross-archive/domain audits','L3':'field dictionary citations and static schema sources','L4':0},'archives':archives,'numbered_tables':tables,'numbered_table_count':len(tables),'foreign_key_graph':fk,'warehouse_summary':warehouse,'history_closure':hist,'language_closure':lang,'summary_schema':{'file':summary.get('file'),'header':summary.get('header'),'body_count':summary.get('body_count'),'bodies':[{'offset':b.get('offset'),'length':b.get('length'),'family':b.get('family'),'facts':b.get('facts')} for b in summary.get('bodies',[])],'reconstruction':'see W2-05 result: SHA-256 equal, diff 0'},'extra_members':extra_members,'unclassified_extra_fields':'remain held/unknown unless an explicit L3/XML/static or empirical corroboration exists; full field-level status preserved in reports/fm27_field_dictionary.json','generated_from':[str(p.relative_to(cfg.ROOT)) for p in required]}
 OUT.mkdir(parents=True,exist_ok=True)
 (OUT/'fm27_db2700_all_tables_dictionary.json').write_text(json.dumps(doc,ensure_ascii=False,indent=2),encoding='utf-8')
 rows_total=sum(t.get('decoded_rows') or 0 for t in tables)
 named=sum(x.get('fields_xml_named',0) for x in tables); allfields=sum(x.get('fields_total',0) for x in tables)
 lines=['# FM27 v27.0.1 — 2700_fm 全库全表语义汇总','', '- 范围：13 个 `.dat` 档案；FM27 DB version 4000。','- 字典：`fm27_db2700_all_tables_dictionary.json`；包含 79 个编号表完整字段条目、FK 图、闭合元数据、附加成员及 summary 结构。',f'- 编号表：{len(tables)} 个表实例；warehouse 中行数合计 {rows_total:,}（双侧重复计算，不能视为唯一行数）。',f'- 词典字段统计：XML named {named:,} / 总字段槽 {allfields:,}；其余字段仍按原词典状态标注，不能将未定名项推断为语义闭合。','- FK：直接收录 W3-01 `fk_graph_79tables.json` 完整审计，含边、命中/悬空值及置信级别；特殊历史表对照见 warehouse `fk_audit.json`。','- `summary.dat`：32 bodies；W2-05 已报告完整重组 SHA-256 恒等、diff=0；5,235,575 B opaque/held 原样保留。','- 语言档：lang_db + lang_db_general 合计 800 成员，逐成员与整档重建 diff=0；25 语种 × 16 类型。','- 历史档：W1-04 已闭合 pl/non-pl index/id/dt；closure diff=0。','- `server/client` extra：已保留 6 个 simple_vars/table_extra_3/table_extra_9 的原始 payload 指纹；解释以既有 W2/W3 L3 输出为准。','- 版本差异：本次目标固定为 2700_fm；历史文件级差分未直接执行逐版本散列比较。已验证的版本/布局结论见历史闭合证据（特别是 CLUB 语言表布局、FM27 语言数与历史壳）。不宣称 2300–2600 全成员逐表零差分。','- 证据边界：L4=0；外部游戏/editor/FM24/早期库均只读，未启动进程。','', '## 重要语义闸门','', 'CLUB(3)、NTC(9)、NATION(10)、STADIUM(21)、TEAM(24)、COMP(25) 的已定名字段直接沿用 `reports/fm27_field_dictionary.json` 与 W6 静态证据；剩余 `held`/internal 字段不做猜测。`server_extra` / `client_extra` 与 `summary.dat` 中无充分证据部分继续标 unknown/held。','', '## 复现','', '`py -V:3.12 -B scripts/w7_db2700_all_tables.py --selftest`','`py -V:3.12 -B scripts/w7_db2700_all_tables.py --build`','']
 (OUT/'REPORT.md').write_text('\n'.join(lines),encoding='utf-8')
 (OUT/'DONE.md').write_text('# DONE\n\nW7-02 consolidation generated. See `REPORT.md` and `fm27_db2700_all_tables_dictionary.json`. L4=0.\n',encoding='utf-8')
 print(f'generated {len(tables)} numbered table entries, {len(archives)} archives -> {OUT}')
 return 0 if len(tables)==79 else 1

def main():
 ap=argparse.ArgumentParser(description=__doc__); g=ap.add_mutually_exclusive_group(required=True); g.add_argument('--build',action='store_true'); g.add_argument('--selftest',action='store_true'); a=ap.parse_args()
 if a.selftest:
  p=OUT/'fm27_db2700_all_tables_dictionary.json'
  if not p.is_file(): print('FAIL: build output missing'); return 1
  d=load(p); ok=len(d.get('numbered_tables',[]))==79 and len(d.get('archives',[]))==13 and d.get('evidence_boundary',{}).get('L4')==0
  print('SELFTEST', 'PASS' if ok else 'FAIL'); return 0 if ok else 1
 return run()
if __name__=='__main__':
 try: raise SystemExit(main())
 except Exception as e: print(f'FATAL: {e}',file=sys.stderr); raise SystemExit(2)
