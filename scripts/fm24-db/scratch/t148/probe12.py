import json, struct, collections, sqlite3
from pathlib import Path
b=Path('scratch/t148/out/_t25_server.bin').read_bytes()
cen=json.load(open('scratch/t66/out/census.json',encoding='utf-8'))
rows=cen['sides']['server']['rows']; col=cen['sides']['server']['collections']
db=sqlite3.connect('scratch/t139/out/fm24_core.sqlite')
nations={r[0]:r[1] for r in db.execute('select uid,dbid from nations')}
print('nations sample', list(nations.items())[:5], 'max uid', max(nations))
e=col['+0xe8'][0]
for it in e[6][:20]:
    d=b[it[0]:it[1]]
    tag,u=struct.unpack_from('<hI',d,0)
    print(d.hex(),'tag',tag,'u32',u,'b6',d[6],'b7',d[7],'b8',d[8],'b9',d[9],'b10',d[10],'b11',d[11])
print('--- +0x100 uid 62,129131')
for uid in (62,129131,47):
    i=[k for k,r in enumerate(rows) if r[3]==uid]
    if not i: continue
    for it in col['+0x100'][i[0]][6]:
        d=b[it[0]:it[1]]
        print(uid, d.hex(), 'b0',d[0],'u16a',struct.unpack_from('<H',d,1)[0],'u16b',struct.unpack_from('<H',d,3)[0])
