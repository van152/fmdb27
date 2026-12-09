"""Validate +30 u32 as current club duni against hist oracle across all rows with oracle."""
import pickle, collections, numpy as np
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
oracle=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/hist_oracle.pkl','rb'))
full=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/hist_full.pkl','rb'))
stat=collections.Counter(); mismatch=[]
for s,e,o,pid,nm in rows:
    oc=oracle.get(pid)
    if not oc: stat['no_oracle']+=1; continue
    v=d[s+4]
    if v!=2: stat[f'v{v}']+=1; continue
    if e-s<40: stat['short']+=1; continue
    val=int.from_bytes(d[s+30:s+34],'little')
    seq=[x[2] for x in full.get(pid,[])]
    if val==oc['club']: stat['eq_last']+=1
    elif val in seq: stat['in_seq']+=1
    elif val==0 or val==0xFFFFFFFF: stat['null']+=1
    else:
        stat['other']+=1
        if len(mismatch)<8: mismatch.append((pid,nm,val,oc['club'],seq[-3:]))
print(stat.most_common())
for m in mismatch: print(m)
