"""Segment people_db rows by header kind: how many rows, what sizes, is rel108 valid there?"""
import numpy as np, pickle, collections
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
def is_date(v):
    y=v>>16; doy=v&0xffff
    return 1900<=y<=2035 and 1<=doy<=366
# classify by length
buckets=collections.Counter()
for s,e,o,pid,nm in rows:
    L=e-s
    buckets['short<600' if L<600 else ('600-1000' if L<1000 else ('1000-1400' if L<1400 else '>=1400'))]+=1
print(buckets)
# for rows >=600, check rel108 date presence
stat=collections.Counter()
for s,e,o,pid,nm in rows:
    L=e-s
    if L<600: continue
    v=int.from_bytes(d[s+108:s+112],'little')
    stat['date' if is_date(v) else 'other']+=1
print(stat)
# sample long rows: does rel108 hold?
long_rows=[r for r in rows if 600<=r[1]-r[0]<2000]
print('sample long',len(long_rows))
for r in long_rows[:3]:
    s,e,o,pid,nm=r
    print(pid,nm,'len',e-s,'rel104..116',d[s+104:s+116].hex(' '))
