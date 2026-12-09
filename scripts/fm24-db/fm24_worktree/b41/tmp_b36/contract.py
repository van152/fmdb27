"""Contract slots: for Messi (contract to 2025-12-31) find all dates and their neighbourhoods."""
import pickle
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
import collections
def isd(v):
    y=v>>16; doy=v&0xffff
    return 1990<=y<=2035 and 1<=doy<=366
v2=[(s,e) for s,e,o,pid,nm in rows if 900<=e-s<=1600 and d[s+4]==2]
# doy histogram at rel 428 and 624 and 588
for rel in (428,432,588,624,332,336,380,384):
    doys=collections.Counter(); yrs=collections.Counter()
    for s,e in v2[:8000]:
        v=int.from_bytes(d[s+rel:s+rel+4],'little')
        if isd(v):
            doys[v&0xffff]+=1; yrs[(v>>16)]+=1
    print(f'rel{rel}: doy {doys.most_common(3)} years {yrs.most_common(4)}')
