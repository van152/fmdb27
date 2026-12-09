"""Test whether each people_db row starts with its own ordinal word."""
import numpy as np, pickle, collections
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
same=0; diff=0; samples=[]
for s,e,o,pid,nm in rows[:50000]:
    w=int.from_bytes(d[s:s+4],'little')
    if w==o: same+=1
    else:
        diff+=1
        if len(samples)<8: samples.append((s,o,w,d[s:s+8].hex(' ')))
print('startword==ordinal',same,'diff',diff)
for x in samples: print(x)
# also check the word just BEFORE start (i.e., end of prev row minus 12)
print('--- check second u32 at start')
c=collections.Counter()
for s,e,o,pid,nm in rows[:50000]:
    c[int.from_bytes(d[s+4:s+5],'little')]+=1
print('byte at start+4',c.most_common(5))
