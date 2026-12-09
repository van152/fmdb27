"""+108 semantics: compare with last-season joined date; compute precision/recall by variant."""
import pickle, collections
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
join=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/join_dates.pkl','rb'))
def isdate(v):
    y=v>>16; doy=v&0xffff
    return 1900<=y<=2035 and 1<=doy<=366
stat=collections.Counter()
for s,e,o,pid,nm in rows:
    v=int.from_bytes(d[s+108:s+112],'little') if e-s>=112 else 0
    j=join.get(pid)
    vv=d[s+4]
    if j:
        packed=(j[0]<<16)|j[1]
        if v==packed: stat[('hit108',vv)]+=1
        elif isdate(v): stat[('date_other',vv)]+=1
        else: stat[('nodate',vv)]+=1
    else:
        stat[('no_join',vv,'date' if isdate(v) else 'nodate')]+=1
for k,c in sorted(stat.items(), key=lambda x:-x[1])[:14]: print(k,c)
