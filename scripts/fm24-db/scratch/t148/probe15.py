import json, struct, collections, sqlite3
from pathlib import Path
b=Path('scratch/t148/out/_t25_server.bin').read_bytes()
cen=json.load(open('scratch/t66/out/census.json',encoding='utf-8'))
rows=cen['sides']['server']['rows']; col=cen['sides']['server']['collections']
db=sqlite3.connect('scratch/t139/out/fm24_core.sqlite')
ndbid=set(r[0] for r in db.execute('select dbid from nations'))
nuid=set(r[0] for r in db.execute('select uid from nations'))
lev={r[0]:r[1] for r in db.execute('select uid,levl from competitions')}
cnt=collections.Counter(); hit=0; tot=0; b7s=collections.Counter(); lv=collections.Counter()
for i,e in enumerate(col['+0xe8']):
    for it in e[6]:
        d=b[it[0]:it[1]]
        b6,b7=d[6],d[7]; u=struct.unpack_from('<H',d,8)[0]
        cnt['b6_in_nation_dbid']+= b6 in ndbid
        cnt['tot']+=1
        b7s[b7]+=1; lv[u]+=1
print('+0xe8 b6 in nation dbid:', cnt['b6_in_nation_dbid'], '/', cnt['tot'])
print(' b7 distinct', len(b7s), sorted(b7s)[:20], b7s.most_common(6))
print(' u16@8 values', sorted(lv.items())[:25])
ok=bad=0
for i,e in enumerate(col['+0x100']):
    if not e[5]: continue
    uid=rows[i][3]; items=[(b[it[0]], struct.unpack_from('<HH',b,it[0]+1)) for it in e[6]]
    L=lev.get(uid)
    last=items[-1]
    if last[1][1]==0 and L is not None:
        if last[0]==L-1: ok+=1
        else: bad+=1
print('+0x100 last era b0==levl-1:', ok, 'mismatch', bad)
