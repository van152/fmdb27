import json
from pathlib import Path
s=json.loads(Path('reports/editor_schema/rule_groups.json').read_text(encoding='utf-8'))
targets={'main_stage_name_2','sub_stage_name_2','number_teams_2'}
def walk(x,path='$'):
    if isinstance(x,dict):
        if x.get('field') in targets:
            print(path, 'field',x.get('field'),'type',x.get('type'),'other', {k:v for k,v in x.items() if k in ('default','field','type','hint','id')})
        for k,v in x.items():walk(v,f'{path}.{k}')
    elif isinstance(x,list):
        for i,v in enumerate(x):walk(v,f'{path}[{i}]')
walk(s)
