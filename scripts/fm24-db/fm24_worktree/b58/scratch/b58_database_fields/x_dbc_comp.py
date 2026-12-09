import json, collections, sys
P=r'<work-root>/fm24/reports/editor_fmf/dbc_decoded/世界0.26.2.json'
d=json.load(open(P,encoding='utf-8'))
recs=d['db_changes_table']['records']
# find records whose database_table_type == 25 (comp)
comp=[]
for r in recs:
    f={x['field_code_reversed_candidate']:x for x in r['fields']}
    tt=None
    for k in ('dtty','database_table_type'):
        if k in f:
            tt=f[k]['value'].get('value')
    if tt==25: comp.append(r)
print('comp records', len(comp))
fields=collections.Counter()
for r in comp:
    for x in r['fields']:
        fields[x['field_code_reversed_candidate']]+=1
print(fields.most_common(40))
# print one full record with nested props
def walk(node, depth=0, out=None):
    out=out or []
    for x in node:
        v=x['value']
        out.append(('  '*depth)+f"{x['field_code_reversed_candidate']}/{x['field_code_raw']} type={v.get('type_name')} val={v.get('value') if len(str(v.get('value')))<60 else str(v.get('value'))[:60]}")
        if v.get('type_name')=='record':
            walk(v['fields'], depth+1, out)
    return out
print('\n'.join(walk(comp[0]['fields'])))
