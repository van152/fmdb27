import json,sys
from pathlib import Path
sys.path.insert(0,'scripts')
import editor_preflight as P
schema=P._read_json(P.DEFAULT_SCHEMA); pmap=P._read_json(P.DEFAULT_PROPERTY_MAP)
ref=json.loads(Path('reports/editor_fmf/dbc_decoded/中国入欧洲.json').read_text(encoding='utf-8'))
R=P.inspect_decoded(ref,schema,pmap,None,source='dbc')
for v in R['violations']:
    print(v['record_index'], v['rule_id'], v['severity'])
    print('   ', json.dumps({k:v[k] for k in ('table','entity','db_unique_id','property','subfield','message')},ensure_ascii=False)[:300])
    print('   details', json.dumps(v['details'],ensure_ascii=False)[:300])
