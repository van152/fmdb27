"""Extract the 544-new-person ADDR records with Pdob/Pcjd/Pcsd/Pcex from 世界0.3.2 DBC."""
import json, collections, pickle
p=r'D:/tmp/fm24/reports/editor_fmf/dbc_decoded/世界0.3.2.json'
dd=json.load(open(p,encoding='utf-8'))
rows=[]
for r in dd['db_changes_table']['records']:
    f={x['field_code_reversed_candidate']:x for x in r['fields']}
    code=None
    if 'prty' in f and isinstance(f['prty']['value'].get('value'),int):
        code=f['prty']['value']['value'].to_bytes(4,'big').decode('latin1')
    if code=='ADDR':
        rows.append(r)
print('ADDR records',len(rows))
print(json.dumps(rows[0],ensure_ascii=False)[:1600])
