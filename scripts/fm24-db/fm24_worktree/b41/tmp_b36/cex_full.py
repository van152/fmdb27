"""Full contract-block scan: coverage + date distribution + Pcsd/contract-type following bytes."""
import pickle, datetime, collections, re
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
def dec(v):
    y=v>>16; doy=v&0xffff
    if 1900<=y<=2060 and 1<=doy<=366:
        try: return (datetime.date(y,1,1)+datetime.timedelta(days=doy-1)).isoformat()
        except: return None
def contract(body):
    pat=b'\xff\xff\xff\xff\xff\xff\xff'
    i=body.find(pat)
    while i>=0 and i+15<len(body):
        v=int.from_bytes(body[i+7:i+11],'little')
        if body[i+11:i+15]==bytes.fromhex('01006c07'):
            ds=dec(v)
            if ds and ds>'1990':
                return (ds, int.from_bytes(body[i+15:i+17],'little'), int.from_bytes(body[i+17:i+19],'little'))
        i=body.find(pat,i+1)
    return None
stat=collections.Counter(); years=collections.Counter(); types=collections.Counter()
for s,e,o,pid,nm in rows:
    body=d[s:e]
    c=contract(body)
    if c:
        stat['found']+=1; years[c[0][:4]]+=1; types[c[1]]+=1
    else: stat['none']+=1
print(stat.most_common())
print('expiry year dist',years.most_common(10))
print('contract type dist',types.most_common(8))
