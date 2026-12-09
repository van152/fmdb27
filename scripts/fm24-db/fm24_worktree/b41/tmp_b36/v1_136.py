"""v1: +136 u32 club? validate eq_last rate."""
import pickle, collections
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
oracle=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/hist_oracle.pkl','rb'))
full=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/hist_full.pkl','rb'))
stat=collections.Counter()
for s,e,o,pid,nm in rows:
    if d[s+4]!=1: continue
    oc=oracle.get(pid)
    if not oc: continue
    if e-s<140: stat['short']+=1; continue
    val=int.from_bytes(d[s+136:s+140],'little')
    seq=[x[2] for x in full.get(pid,[])]
    if val==oc['club']: stat['eq_last']+=1
    elif val in seq: stat['in_seq']+=1
    elif val in (0,0xFFFFFFFF): stat['null']+=1
    else: stat['other']+=1
print(stat.most_common())
