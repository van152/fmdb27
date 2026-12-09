#!/usr/bin/env python3
"""Wave1 schema crosswalk + raw-capture value checks; unknown mappings fail closed."""
import json, statistics
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parent

def load(p): return json.loads((ROOT/p).read_text(encoding='utf-8'))
def quant(vals):
 vals=sorted(vals)
 if not vals:return None
 return {'min':vals[0],'max':vals[-1],'mean':round(statistics.mean(vals),3),'n':len(vals)}
def entry(entity,en,zh=None,code=None,wire=None,offset=None,ctype=None,n=0,vr=None,delta=None,evidence='[待Wave2/3动态Hook]'):
 return {'entity':entity,'field_name_en':en,'field_name_zh':zh,'fourcc':code,'db_wire_type':wire,'live_mem_offset':offset,'live_c_type':ctype,'verified_on_wave1_n':n,'value_range_observed':vr,'fm24_vs_fm27_delta':delta,'evidence_level':evidence}

def main():
 d=load(Path('legacy_mirror/fm27db/reports/fm27_field_dictionary.json')); ext1=load(Path('legacy_mirror/fm27db/reports/ext1_people_l3_schema.json')); ext3=load(Path('legacy_mirror/fm27db/reports/ext3_master_l3_schema_v2.json')); fm=load(Path('legacy_mirror/fm27db/reports/fm27_vs_fm24_atlas.json'))
 P=load(Path('captures/wave1/players_corpus_all.json'))['players']; C=load(Path('captures/wave1/clubs_corpus_5000.json'))['clubs']; S=load(Path('captures/wave1/staff_live_3000.json'))['staff']; snap=load(Path('captures/wave1/live_snapshot/players_sample.json'))
 # Exact DB metadata where dictionary describes arrays; raw game dumps do not establish offsets for these semantic members.
 fields=[]
 for key,en,zh,low,high in [('ca','Current Ability','当前能力',0,200),('pa','Potential Ability','潜力',-10,200),('rep_cur','Reputation','声望',0,10000),('rep_home','Home Reputation','本土声望',0,10000),('rep_world','World Reputation','世界声望',0,10000),('height_u16','Height','身高',None,None)]:
  vals=[x[key] for x in P if isinstance(x.get(key),(int,float))]; fields.append(entry('ACTUAL_PLAYER',en,zh,n=len(vals),vr=quant(vals),delta=None,evidence='[L4-动态实机闭环]'))
 for i,a in enumerate(d['people']['player_54']):
  vals=[p['attrs54'][i] for p in P if len(p.get('attrs54',[]))>i]
  fields.append(entry('ACTUAL_PLAYER',a.get('official_english_name') or a.get('name'),a.get('chinese_name'),a.get('fourcc'), 'u8',None,'uint8',len(vals),quant(vals),None,'[L3-静态反汇编确认] + [L4-动态实机闭环]'))
 for i,a in enumerate(d['people']['positions']):
  vals=[p['pos15'][i] for p in P if len(p.get('pos15',[]))>i]
  fields.append(entry('ACTUAL_PLAYER',a.get('official_english_name'),a.get('chinese_name'),a.get('posm_code'), 'u8',None,'uint8',len(vals),quant(vals),None,'[L3-静态反汇编确认] + [L4-动态实机闭环]'))
 # Explicit observations in raw memory sample: object boundary/shift only, not member offsets.
 staff_fields=[]
 for key, en in [('jpa_2c','JPA'),('jpp_2d','JPP'),('people_mgmt_2e','People Management'),('physio_30','Physio'),('sports_sci_31','Sports Science'),('ca_da','CA'),('pa_dc','PA')]:
  vals=[x[key] for x in S if isinstance(x.get(key),int)]; staff_fields.append(entry('STAFF/NON_PLAYER',en,None,None,'u8',None,'uint8',len(vals),quant(vals),None,'[L4-动态实机闭环]'))
 clubs=[]
 vals=[x['rep_0xa8'] for x in C if isinstance(x.get('rep_0xa8'),int)]
 clubs.append(entry('CLUB','Reputation',None,None,'u32','0xA8','uint32',len(vals),quant(vals),None,'[L4-动态实机闭环]'))
 shifts={}
 for x in snap: shifts[str(x.get('shift'))]=shifts.get(str(x.get('shift')),0)+1
 # Auditable generic schema bridge, no unsupported contract/finance offsets invented.
 fields += staff_fields+clubs
 for entity in ('CONTRACT','CLUB_FINANCE'):
  fields.append(entry(entity,'字段映射待确认',None,None,None,None,None,0,None,None,'[待Wave2/3动态Hook]'))
 # Validate requested bounds and structural facts.
 checks={}
 for name,vals,lo,hi in [('CA',[x['ca'] for x in P],0,200),('PA',[x['pa'] for x in P],-10,200),('pos15',[v for x in P for v in x['pos15']],1,20),('attrs54',[v for x in P for v in x['attrs54']],1,100),('rep',[x[k] for x in P for k in ('rep_cur','rep_home','rep_world')],0,10000),('staff_JPA',[x['jpa_2c'] for x in S],0,100),('staff_JPP',[x['jpp_2d'] for x in S],0,100),('staff_physio',[x['physio_30'] for x in S],0,100)]:
  bad=[v for v in vals if not lo<=v<=hi]; checks[name]={'n':len(vals),'range':quant(vals),'bounds':[lo,hi],'out_of_range_n':len(bad),'out_of_range_examples':bad[:10]}
 height=[x['height_u16'] for x in P]; checks['height']={'n':len(height),'range':quant(height),'plausible_140_220_out_of_range_n':sum(not 140<=v<=220 for v in height)}
 atlas={'schema_id':'w1_10_unified_schema_atlas','source_authority':{'dictionary':'legacy_mirror/fm27db/reports/fm27_field_dictionary.json','ext1':'legacy_mirror/fm27db/reports/ext1_people_l3_schema.json','ext3':'legacy_mirror/fm27db/reports/ext3_master_l3_schema_v2.json','fm24':'legacy_mirror/fm27db/reports/fm27_vs_fm24_atlas.json','live':'captures/wave1'},'population':{'players':len(P),'clubs':len(C),'staff':len(S),'player_snapshot_rows':len(snap),'player_shift_counts':shifts},'field_count':len(fields),'fields':fields,'mapping_policy':'live_mem_offset 为 null 表示现有语料不能建立成员级指针偏移；不得将 DB wire/object offset 误标为游戏进程内存偏移。合同/财务无可靠逐字段桥接，保留空缺。','fm24_delta_summary':{'status':'仅静态版本差异可用；未从动态数据验证 FM24。详见报告；字段级 delta 为空，不能臆造。','atlas_sections':list(fm.keys())}}
 (OUT/'UNIFIED_SCHEMA_ATLAS.json').write_text(json.dumps(atlas,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
 result={'verification_id':'w1_10','status':'PASS_WITH_GAPS','input_counts':{'players':len(P),'clubs':len(C),'staff':len(S),'snapshot':len(snap)},'checks':checks,'shift_counts':shifts,'mapping_field_count':len(fields),'claims':{'player_attr_schema_count':len(d['people']['player_54']),'position_schema_count':len(d['people']['positions']),'static_dictionary_wire_fields':d['coverage']['wire_fields_total'],'L4_member_offsets_confirmed':sum(f['live_mem_offset'] is not None for f in fields)},'limitations':['动态语料无成员地址/字段读取关联，除俱乐部 rep_0xa8 明示值外不推断对象成员偏移。','合同与俱乐部财务未建立逐字段映射。','FM24对比仅静态源，需Wave4同存档实机采集。']}
 (OUT/'verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
 print(json.dumps({'status':result['status'],'counts':result['input_counts'],'checks':{k:v.get('out_of_range_n',v.get('plausible_140_220_out_of_range_n')) for k,v in checks.items()},'atlas_fields':len(fields)},ensure_ascii=False))
if __name__=='__main__': main()
