import json, struct, collections, sqlite3
from pathlib import Path
b=Path('scratch/t148/out/_t25_server.bin').read_bytes()
cen=json.load(open('scratch/t66/out/census.json',encoding='utf-8'))
rows=cen['sides']['server']['rows']; col=cen['sides']['server']['collections']
uid2row={r[3]:i for i,r in enumerate(rows)}
def c0(uid):
    out={}
    i=uid2row[uid]
    for it in col['+0xc0'][i][6]:
        p=it[0]; cat=b[p+1]; m=struct.unpack_from('<I',b,p+2)[0]; p+=6
        for _ in range(m):
            r=b[p:p+12]; p+=12
            out[(cat,r[1])]=(struct.unpack_from('<II',r,4), r[2], r[3])
    return out
for uid in (11,102415,1301394):
    print(uid, c0(uid))
print('--- +0xd8 C values'); cc=collections.Counter()
for e in col['+0xd8']:
    for it in e[6]:
        d=b[it[0]:it[1]]; cc[(d[8],d[9])]+=1
print(cc.most_common(10))
print('--- +0xd0 C values'); cc=collections.Counter()
for e in col['+0xd0']:
    for it in e[6]:
        d=b[it[0]:it[1]]; cc[d[8]]+=1
print(cc.most_common(10))
print('--- +0x100 vs levl')
db=sqlite3.connect('scratch/t139/out/fm24_core.sqlite')
lev={r[0]:r[1] for r in db.execute('select uid,levl from competitions')}
lang=json.load(open('scratch/t143/out/lang_db_schema.json',encoding='utf-8'))
names={s['uid']:s['localizations'].get('8',{}).get('selected',{}).get('primary_name') for s in lang['showcase']}
hits=0
for uid,i in list(uid2row.items())[:0]: pass
for i,e in enumerate(col['+0x100']):
    if not e[5]: continue
    uid=rows[i][3]; items=[(b[it[0]], struct.unpack_from('<HH',b,it[0]+1)) for it in e[6]]
    print(uid, names.get(uid), 'levl',lev.get(uid), items[:5])
