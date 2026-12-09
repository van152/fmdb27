import json,sys
from pathlib import Path
sys.path.insert(0,'scripts')
import xml2dbc as X
from modding_encode_dbc import encode_payload, build_dbc
from modding_decode_dbc import parse_payload
import editor_preflight as P
base=Path('<home>/Documents/Sports Interactive/Football Manager 2024/editor data')
fm=X.FieldMap(X.read_json(X.TABLES_PATH), {}, X.read_json(X.SCHEMA_PATH))
root,proj,st=X._check_map_and_xml(base/'世界0.3.2.xml',fm)
# minimal shape: only db_changes_table
mini={'header':proj['header'],'root_properties_before_files':proj['root_properties_before_files'],
      'file_records':proj['file_records'],'root_properties_after_files':proj['root_properties_after_files'],
      'db_changes_table':proj['db_changes_table']}
payload=encode_payload(mini)
dbc,rep=build_dbc(mini,payload,False,10)
dec2,reader=parse_payload(payload,'世界0.3.2')
print('payload',len(payload),'rows',dec2['db_changes_table']['record_count'],reader.pos==len(payload))
# compare db_changes only
SCHEMA=P._read_json(P.DEFAULT_SCHEMA); PMAP=P._read_json(P.DEFAULT_PROPERTY_MAP)
a=P.inspect_decoded(mini,SCHEMA,PMAP,None,'proj')
b=P.inspect_decoded(dec2,SCHEMA,PMAP,None,'chain')
print(a['summary'],b['summary'])
ref=json.loads(Path('reports/editor_fmf/dbc_decoded/世界0.3.2.json').read_text(encoding='utf-8'))
c=P.inspect_decoded(ref,SCHEMA,PMAP,None,'ref')
print('ref',c['summary'])
