"""Find all date-encoded u32 (year<<16|doy) in each known player's row; correlate with known dates."""
import pickle, struct, collections, datetime
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
def doy2date(y,doy):
    try: return (datetime.date(y,1,1)+datetime.timedelta(days=doy-1)).isoformat()
    except Exception: return f'{y}/{doy}?'
def scan(body):
    out=[]
    for i in range(0,len(body)-3):
        v=int.from_bytes(body[i:i+4],'little')
        y=v>>16; doy=v&0xffff
        if 1900<=y<=2035 and 1<=doy<=366:
            out.append((i,y,doy,doy2date(y,doy)))
    return out
for nm in ['Lionel Andrés Messi Cuccittini','Sergio Busquets Burgos','Erling Braut Haaland','Kylian Mbappé Lottin']:
    r=[x for x in rows if x[4]==nm][0]
    s,e,o,pid,_=r
    body=d[s:e]
    print(f'===== {nm} len={e-s}')
    for i,y,doy,ds in scan(body):
        print(f'  rel={i:6d} (row) value=0x{y<<16|doy:08x} {ds}')
