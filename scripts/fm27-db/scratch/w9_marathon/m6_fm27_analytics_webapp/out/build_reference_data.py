#!/usr/bin/env python3
"""Build compact, local UI data from validated repository artifacts (read-only inputs)."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[4]
OUT=Path(__file__).resolve().parent/'reference_data'
def load(rel): return json.loads((ROOT/rel).read_text(encoding='utf-8'))
def dump(name,data):
 OUT.mkdir(exist_ok=True)
 p=OUT/(name+'.json'); p.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')),encoding='utf-8'); print(f'{p.name}: {p.stat().st_size:,} bytes')
def build_training():
 src=load('fm27game_import/runtime/fmf_out/training_training_sessions.jsb.json'); rows=[]; cur={}
 for r in src['records']:
  path=r.get('path',[])
  if path==['name'] and cur.get('name'):
   rows.append(cur);cur={}
  if not path or 'value' not in r: continue
  if path==['name']:cur['name']=r['value']
  elif path[-1] in ('category','attacking','defensive','goalkeeping','midfield','condition','fatigue','happiness','injuries','sharpness','max_sessions_per_week','ignores_category_limits'):
   if path[-1]=='category':cur['category']=r['value']
   elif path==['condition'] or path==['fatigue'] or path==['happiness'] or path==['injuries'] or path==['sharpness'] or path==['max_sessions_per_week'] or path==['ignores_category_limits']:cur[path[0]]=r['value']
 if cur.get('name'):rows.append(cur)
 # Keep the extraction's observed count visible; do not silently invent missing fields.
 categories={}
 for x in rows:categories[x.get('category','Unknown')]=categories.get(x.get('category','Unknown'),0)+1
 return {'source':'training_training_sessions.jsb.json','count_declared':59,'count_extracted':len(rows),'categories':categories,'sessions':rows}
def build_xg():
 d=load('fm27game_import/tracks/t02_physics_tactics_xg/out/xg_models_summary.json')
 models=[]
 for m in d.get('models',[]):
  models.append({k:m.get(k) for k in ('path','directory_version','shot_type','size_bytes','sha256','coefficients','coefficient_count')})
 return {'latest_version':d.get('latest_version'),'versions':[v.get('version') for v in d.get('versions',[])], 'model_types':d.get('model_types',[]),'models':models,'count':len(models),'note':d.get('count_note')}
def build_enums():
 d=load('scratch/w7_datalayer_full/w6_il2cpp_data_schema_bridge/out/il2cpp_enums_all.json')
 es=[]
 for e in d.get('enums',[]):
  es.append({'full_name':e.get('full_name'),'namespace':e.get('namespace'),'name':e.get('name'),'assembly':e.get('assembly'),'type_index':e.get('type_index'),'member_count':e.get('member_count'),'decoded_count':e.get('decoded_count'),'members':e.get('members',[])})
 return {'enum_count':d.get('enum_count',len(es)),'member_count':d.get('member_count'),'source':d.get('source'),'enums':es}
def build_fields():
 d=load('reports/fm27_field_dictionary.json'); tables=[]; fields=[]
 for key,t in d.get('tables',{}).items():
  tables.append({'key':key,'archive':t.get('archive'),'table_id':t.get('table_id'),'classes':t.get('classes',[]),'label':t.get('chinese_label') or key,'rows_header':t.get('rows_header'),'fields_total':t.get('fields_total'),'fields_xml_named':t.get('fields_xml_named')})
  for f in t.get('fields',[]):
   fields.append({'table':key,'label':t.get('chinese_label') or key,'wire_pos':f.get('wire_pos'),'wire_len':f.get('wire_len'),'fourcc':f.get('fourcc'),'fourcc_all':f.get('fourcc_all'),'class':f.get('row_class'),'type':f.get('xml_type') or f.get('c_type'),'name':f.get('official_english_name'),'zh':f.get('chinese_name'),'name_status':f.get('name_status'),'enum_refs':f.get('enum_refs',[])})
 return {'coverage':d.get('coverage',{}),'tables':tables,'fields':fields}
def main():
 dump('training',build_training());dump('xg_models',build_xg());dump('il2cpp_enums',build_enums());dump('field_dictionary',build_fields())
if __name__=='__main__':main()
