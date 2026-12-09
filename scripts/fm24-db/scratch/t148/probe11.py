import json, struct, collections, sqlite3
from pathlib import Path
b=Path('scratch/t148/out/_t25_server.bin').read_bytes()
cen=json.load(open('scratch/t66/out/census.json',encoding='utf-8'))
rows=cen['sides']['server']['rows']; col=cen['sides']['server']['collections']
lang=json.load(open('scratch/t143/out/lang_db_schema.json',encoding='utf-8'))
names={s['uid']:s['localizations'].get('8',{}).get('selected',{}).get('primary_name') for s in lang['showcase']}
db=sqlite3.connect('scratch/t139/out/fm24_core.sqlite')
meta={r[0]:r[1:] for r in db.execute('select uid,culn,cnat,levl,CICF,cmnl,ccti from competitions')}
def show(slot, limit=8):
    ids=[i for i,e in enumerate(col[slot]) if e[5]]
    print(f'== {slot}: {len(ids)} rows')
    for i in ids[:limit]:
        uid=rows[i][3]; e=col[slot][i]
        items=[]
        for it in e[6][:6]:
            items.append(b[it[0]:it[1]].hex())
        print('  uid',uid,'n',e[5],names.get(uid) or '-',meta.get(uid),'->',items)
show('vec18'); show('+0xe8',6); show('+0x100',6)
