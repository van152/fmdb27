import json
from pathlib import Path
d=json.loads(Path('reports/editor_gen/b52_evidence/rule_group_field_metadata.json').read_text(encoding='utf-8'))
s=json.loads(Path('reports/editor_schema/rule_groups.json').read_text(encoding='utf-8'))
fields=[]
def walk(x):
    if isinstance(x,dict):
        if isinstance(x.get('field'),str):fields.append(x['field'])
        for v in x.values():walk(v)
    elif isinstance(x,list):
        for v in x:walk(v)
walk(s)
for name in ('main_stage_name_2','sub_stage_name_2','number_teams_2'):
    print(name,'metadata',[r['metadata_code_be_ascii'] for r in d['metadata_registry']['metadata_registrations'] if r['field_name']==name],'schema_count',fields.count(name))
