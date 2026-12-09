"""Contract block rule: find `ff ff ff ff ff ff ff` + date + `01 00 6c 07`; validate on 3 known players."""
import pickle, datetime, collections
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
by={}
for r in rows:
    if r[4]: by.setdefault(r[4],r)
nsent=b'\x6c\x07\x01\x00'   # note: 0x076c0001 = 1900-01-01 ; bytes 01 00 6c 07
def dec(v):
    y=v>>16; doy=v&0xffff
    if 1900<=y<=2035 and 1<=doy<=366:
        return (datetime.date(y,1,1)+datetime.timedelta(days=doy-1)).isoformat()
    return None
for nm in ('Lionel Andrés Messi Cuccittini','Sergio Busquets Burgos','Jordi Alba Ramos','Kylian Mbappé Lottin','Erling Braut Haaland','Kevin De Bruyne'):
    r=by.get(nm)
    if not r: print('miss',nm); continue
    s,e=r[0],r[1]; body=d[s:e]
    hits=[]
    pat=b'\xff\xff\xff\xff\xff\xff\xff'
    i=body.find(pat)
    while i>=0:
        v=int.from_bytes(body[i+7:i+11],'little')
        if dec(v) and body[i+11:i+15]==bytes.fromhex('01006c07'):
            hits.append((i,dec(v)))
        i=body.find(pat,i+1)
    print(f'{nm[:30]:32s} contract-block hits {hits[:4]}')
