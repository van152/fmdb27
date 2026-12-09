import json, struct, collections
from pathlib import Path
b=Path('scratch/t148/out/_t25_server.bin').read_bytes()
c=json.load(open('scratch/t66/out/census.json',encoding='utf-8'))
rows=c['sides']['server']['rows']; col=c['sides']['server']['collections']['vec18']
mid=collections.Counter(); tail=collections.Counter(); tag=collections.Counter()
per_row=[]
for i,e in enumerate(col):
    vals=[]
    for it in e[6]:
        at,end=it[0],it[1]; d=b[at:end]
        tag[d[0]]+=1
        mid[struct.unpack_from('<H',d,5)[0]]+=1
        tail[(d[7],d[8] if len(d)>8 else None)]+=1
        vals.append((struct.unpack_from('<I',d,1)[0], d[7], d[8] if len(d)>8 else None))
    if vals: per_row.append((i,rows[i][3],len(vals),vals[:3]))
print('tag',tag)
print('mid u16 top', mid.most_common(10), 'distinct', len(mid))
print('tail d7 hist', collections.Counter(k[0] for k in tail.elements()).most_common(15))
print('d8 hist', collections.Counter(k[1] for k in tail.elements()).most_common(10))
print('rows with vec18', len(per_row))
for r in per_row[:15]: print(r)
