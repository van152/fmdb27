import json, struct
from pathlib import Path
b=Path('scratch/t148/out/_t25_server.bin').read_bytes()
c=json.load(open('scratch/t66/out/census.json',encoding='utf-8'))
rows=c['sides']['server']['rows']
col=c['sides']['server']['collections']
uid2row={r[3]:i for i,r in enumerate(rows)}
def dump(uid, keys=('+0xc0','+0xc8','+0xd0','+0xd8','+0x100')):
    i=uid2row[uid]; ev=col['+0xc0'][i]
    print('uid',uid,'row',i,'rows',rows[i])
    for k in keys:
        e=col[k][i]
        print(' ',k,e[:7])
        for it in e[6]:
            at,end=it[0],it[1]
            print('    item',at,end,b[at:end].hex(), [struct.unpack_from('<I',b,cs[0])[0] for cs in it[2]] if it[2] else '')
for uid in (11,12,13,5624449):
    if uid in uid2row: dump(uid)
