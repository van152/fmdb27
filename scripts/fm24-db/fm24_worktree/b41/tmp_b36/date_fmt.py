"""Hypothesis: date payload = 4 bytes (v1,v2,v3,v4) where read from END: year=v2<<8|0x0f? Test all 204 Pdob values as (year-400? )."""
import json, glob, os, collections
files=[p for p in sorted(glob.glob(r'D:/tmp/fm24/reports/editor_fmf/dbc_decoded/*.json')) if os.path.basename(p)!='index.json']
rows=[]
for fp in files:
    dd=json.load(open(fp,encoding='utf-8'))
    for r in dd['db_changes_table']['records']:
        f={x['field_code_reversed_candidate']:x for x in r['fields']}
        if 'prty' not in f or not isinstance(f['prty']['value'].get('value'),int): continue
        code=f['prty']['value']['value'].to_bytes(4,'big').decode('latin1')
        if code not in ('Pdob',): continue
        raw=f.get('nwvl',{}).get('value',{}).get('raw_hex')
        if raw: rows.append((code,raw))
print('Pdob values',len(rows))
u=set(raw for _,raw in rows)
# decode: bytes b0 b1 b2 b3 ; b3=0x0f constant ; b2 = year-2000? ; b1 = month? ; b0=day?
import datetime
ok=0; bad=[]
for raw in sorted(u):
    b=bytes.fromhex(raw)
    d,m,y,f=b[0],b[1],b[2],b[3]
    try:
        dt=datetime.date(2000+y,m,d)
        ok+=1
    except Exception as e:
        bad.append((raw,d,m,y,f))
print('valid as day/month/(2000+year)/flag:',ok,'invalid',len(bad))
print('sample bad',bad[:5])
print('first 10:', [(raw, bytes.fromhex(raw)[0],bytes.fromhex(raw)[1],bytes.fromhex(raw)[2]) for raw in sorted(u)[:10]])
print('last 5:', [(raw, bytes.fromhex(raw)[0],bytes.fromhex(raw)[1],bytes.fromhex(raw)[2]) for raw in sorted(u)[-5:]])
