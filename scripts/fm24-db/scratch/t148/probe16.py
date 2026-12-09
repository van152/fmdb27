import json, struct, collections, sqlite3
from pathlib import Path
b=Path('scratch/t148/out/_t25_server.bin').read_bytes()
cen=json.load(open('scratch/t66/out/census.json',encoding='utf-8'))
rows=cen['sides']['server']['rows']; col=cen['sides']['server']['collections']
db=sqlite3.connect('scratch/t139/out/fm24_core.sqlite')
nuid={r[0] for r in db.execute('select uid from nations')}
nat_hit=tot=0; Aset=collections.Counter()
for e in col['+0xe8']:
    for it in e[6]:
        d=b[it[0]:it[1]]; A=d[6]; Aset[A]+=1; tot+=1; nat_hit+= A in nuid
print('+0xe8 A in nation uid:',nat_hit,'/',tot,'distinct A',len(Aset),'min/max',min(Aset),max(Aset))
lev={r[0]:r[1] for r in db.execute('select uid,levl from competitions')}
ok=bad=0
for i,e in enumerate(col['+0x100']):
    if not e[5]: continue
    uid=rows[i][3]; eras=[(b[it[0]],)+struct.unpack_from('<HH',b,it[0]+1) for it in e[6]]
    L=lev.get(uid)
    if L is None or not eras: continue
    mx=max(x[0] for x in eras)
    if mx==L-1: ok+=1
    else: bad+=1
print('+0x100 max(tier)==levl-1:',ok,'else',bad)
c8=[b[it[0]:it[1]] for e in col['+0xc8'] for it in e[6]]
print('+0xc8 n',len(c8))
for k,name in enumerate(['Pfq','Pmn','Pmx','Pob','Pat']):
    print('  ',name,collections.Counter(d[1+k] for d in c8).most_common(8))
print('  tag',collections.Counter(d[0] for d in c8).most_common(4))
d0=[b[it[0]:it[1]] for e in col['+0xd0'] for it in e[6]]
d8=[b[it[0]:it[1]] for e in col['+0xd8'] for it in e[6]]
for nm,ds in (('+0xd0',d0),('+0xd8',d8)):
    dates=collections.Counter(struct.unpack_from('<I',d,10)[0] for d in ds)
    print(nm,len(ds),'enum+20',collections.Counter(d[8] for d in ds).most_common(5),'bool+21',collections.Counter(d[9] for d in ds).most_common(4),
          'uid0 none',sum(1 for d in ds if struct.unpack_from('<I',d,0)[0]==0xffffffff),'uid8 none',sum(1 for d in ds if struct.unpack_from('<I',d,4)[0]==0xffffffff),
          'date sentinel',sum(1 for d in ds if (struct.unpack_from('<I',d,10)[0]&0x1ffff)==1 and (struct.unpack_from('<I',d,10)[0]>>17)==1900))
