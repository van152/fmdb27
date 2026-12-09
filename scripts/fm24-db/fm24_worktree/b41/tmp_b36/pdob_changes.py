"""Find records whose prty is Pdob/Pcjd/Pcex and inspect their value shapes (date encoding!)."""
import json, glob, os, collections
files=[p for p in sorted(glob.glob(r'D:/tmp/fm24/reports/editor_fmf/dbc_decoded/*.json')) if os.path.basename(p)!='index.json']
want={'Pdob','Pcjd','Pcsd','Pcex','Pcti','Phes','Pwes'}
found=collections.defaultdict(list)
for fp in files:
    dd=json.load(open(fp,encoding='utf-8'))
    for r in dd['db_changes_table']['records']:
        f={x['field_code_reversed_candidate']:x for x in r['fields']}
        if 'prty' not in f or not isinstance(f['prty']['value'].get('value'),int): continue
        code=f['prty']['value']['value'].to_bytes(4,'big').decode('latin1')
        if code in want and len(found[code])<3:
            found[code].append((os.path.basename(fp), {k:v['value'] for k,v in f.items() if k!='prty'}))
for c,v in found.items():
    print('===',c)
    for f,payload in v: print(' ',f,json.dumps(payload,ensure_ascii=False)[:400])
print('codes found', {k:len(v) for k,v in found.items()})
