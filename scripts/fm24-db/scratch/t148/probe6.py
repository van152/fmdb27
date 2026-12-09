import json, struct
from pathlib import Path
b=Path('scratch/t148/out/_t25_server.bin').read_bytes()
c=json.load(open('scratch/t66/out/census.json',encoding='utf-8'))
rows=c['sides']['server']['rows']; col=c['sides']['server']['collections']
uid2row={r[3]:i for i,r in enumerate(rows)}
def show(uid):
    i=uid2row[uid]
    print('== uid',uid,'row',i,'rec',rows[i][:3])
    for k in ('vec18','+0xe8','+0x100'):
        e=col[k][i]
        print(' ',k,'pres',e[1],'pay',e[2],'end',e[3],'count_at',e[4],'count',e[5],'nitems',len(e[6]))
        for it in e[6][:40]:
            at,end=it[0],it[1]
            print('    ',at,end,b[at:end].hex())
for u in (11,1301394,1301396):
    if u in uid2row: show(u)
