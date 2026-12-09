"""ADDR records = new person definitions (duni + per-field changes). Extract Pdob/Pcjd/Pcsd/Pcex values."""
import json, collections, pickle
p=r'D:/tmp/fm24/reports/editor_fmf/dbc_decoded/世界0.3.2.json'
dd=json.load(open(p,encoding='utf-8'))
addrs=[]
for r in dd['db_changes_table']['records']:
    f={x['field_code_reversed_candidate']:x for x in r['fields']}
    code=None
    if 'prty' in f and isinstance(f['prty']['value'].get('value'),int):
        code=f['prty']['value']['value'].to_bytes(4,'big').decode('latin1')
    if code!='ADDR': continue
    addrs.append(r)
# find nested field code lists
def walk(v, depth=0, out=None):
    if out is None: out=[]
    if isinstance(v,dict):
        if 'field_code_reversed_candidate' in v: out.append((depth, v['field_code_reversed_candidate'], v.get('value',{}).get('value')))
        for k in ('fields',):
            for ch in v.get(k,[]) or []: walk(ch,depth+1,out)
        if 'value' in v and isinstance(v['value'],dict): walk(v['value'],depth+1,out)
    return out
codes=collections.Counter()
for a in addrs[:5]:
    seq=walk(a['fields'][3]['value'])
    print(json.dumps(seq,ensure_ascii=False)[:900]); print()
    for d,c,v in seq: codes[c]+=1
print(codes.most_common(20))
