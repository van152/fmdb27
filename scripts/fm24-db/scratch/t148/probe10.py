import json, struct, collections
from pathlib import Path
b=Path('scratch/t148/out/_t25_server.bin').read_bytes()
c=json.load(open('scratch/t66/out/census.json',encoding='utf-8'))
rows=c['sides']['server']['rows']; col=c['sides']['server']['collections']
uid2row={r[3]:i for i,r in enumerate(rows)}
# correlation e8 count vs vec18 count
pairs=[]
for i in range(len(rows)):
    n8=len(col['+0xe8'][i][6]); n18=col['vec18'][i][5] or 0
    if n8 or n18: pairs.append((n8,n18))
print('rows with either', len(pairs), 'both', sum(1 for a,b_ in pairs if a and b_))
print('sample (e8,vec18)', pairs[:12])
for uid in (102415,1301394):
    i=uid2row[uid]
    e=col['+0xe8'][i]
    print('== uid',uid,'e8 items',len(e[6]))
    for it in e[6][:10]:
        d=b[it[0]:it[1]]; print('   ',d.hex(), [struct.unpack_from('<h',d,0)[0], struct.unpack_from('<I',d,2)[0], d[6], d[7], struct.unpack_from('<H',d,8)[0], d[10], d[11]])
