import json, collections
for P in [r'<work-root>/fm24/reports/editor_fmf/dbc_decoded/世界0.26.2.json',
          r'<work-root>/fm24/reports/editor_fmf/dbc_decoded/Stadium improvements.json']:
    d=json.load(open(P,encoding='utf-8'))
    recs=d['db_changes_table']['records']
    print('==',P.split('/')[-1],'records',len(recs))
    byt=collections.Counter()
    props=collections.Counter()
    for r in recs:
        f={x['field_code_reversed_candidate']:x for x in r['fields']}
        tt=f.get('dtty',{}).get('value',{}).get('value')
        byt[tt]+=1
        if tt in (25,21,3):
            props[(tt,f.get('prty',{}).get('value',{}).get('value'))]+=1
    print(byt.most_common(10))
    for (tt,p),n in props.most_common(50):
        if isinstance(p,int):
            try: s=p.to_bytes(4,'big').decode('ascii')
            except Exception: s='?'
        else: s=str(p)
        print('  table',tt,'prop',p,'=',s,n)
