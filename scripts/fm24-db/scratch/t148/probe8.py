import json, struct, collections
from pathlib import Path
b=Path('scratch/t148/out/_t25_server.bin').read_bytes()
c=json.load(open('scratch/t66/out/census.json',encoding='utf-8'))
rows=c['sides']['server']['rows']; col=c['sides']['server']['collections']['vec18']
uid2row={r[3]:i for i,r in enumerate(rows)}
for uid in (1301394,1301396,102415,1001959):
    i=uid2row[uid]; e=col[i]
    items=[(struct.unpack_from('<I',b,it[0]+1)[0], struct.unpack_from('<H',b,it[0]+5)[0], b[it[0]+7]) for it in e[6]]
    print('uid',uid,'n',len(items))
    print('  years',collections.Counter(x[1] for x in items))
    print('  stage',collections.Counter(x[2] for x in items))
    print('  first',items[:6])
    # duplicate teams?
    tc=collections.Counter(x[0] for x in items)
    print('  dup teams',[k for k,v in tc.items() if v>1][:5], 'unique',len(tc))
