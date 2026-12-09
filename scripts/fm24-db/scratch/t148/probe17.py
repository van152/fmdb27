import json, struct, collections, sqlite3
from pathlib import Path
b=Path('scratch/t148/out/_t25_server.bin').read_bytes()
cen=json.load(open('scratch/t66/out/census.json',encoding='utf-8'))
rows=cen['sides']['server']['rows']; col=cen['sides']['server']['collections']
db=sqlite3.connect('scratch/t139/out/fm24_core.sqlite')
info={r[0]:(r[1],r[2],r[3]) for r in db.execute('select uid,culn,cnat,levl from competitions')}
hitA=hitB=0; tot=0; pairs=collections.Counter()
for i,e in enumerate(col['+0xe8']):
    if not e[5]: continue
    uid=rows[i][3]; culn,cnat,levl=info.get(uid,(None,None,None))
    As=[]; Bs=[]
    for it in e[6]:
        d=b[it[0]:it[1]]; As.append(d[6]); Bs.append(d[7])
    tot+=1
    if cnat in As: hitA+=1
    if cnat in Bs: hitB+=1
    pairs[(cnat, tuple(sorted(set(As)))[:4])]+=1
print('rows',tot,'A contains cnat',hitA,'B contains cnat',hitB)
print(list(pairs.items())[:6])
# B -> looks like nation? count B in cnat set
cnats={v[1] for v in info.values()}
Bs=collections.Counter()
for i,e in enumerate(col['+0xe8']):
    for it in e[6]:
        Bs[b[it[0]+7]]+=1
print('B in cnat set:', sum(v for k,v in Bs.items() if k in cnats), '/', sum(Bs.values()), 'distinct B', len(Bs))
