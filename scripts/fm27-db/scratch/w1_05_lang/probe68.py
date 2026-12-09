exec(open('scratch/w1_05_lang/probe46.py',encoding='utf-8').read().split("en=get(8,3)")[0])
from collections import Counter
for lid in (8,2,1000002):
    d_=get(lid,9); ks=list(d_)
    print('lid',lid,'rows',len(ks),'distinct',len(set(ks)),'sorted',ks==sorted(ks))
# now per-lang row counts for every table
lids=[2,6,7,8,10,11,12,15,16,17,18,19,21,22,24,25,30,32,58,78,1000000,1000001,1000002,1000003,1000004]
for tid in (0,2,3,5,6,7,9,18,19,21,23,25,35,47,56):
    cnts={lid:len(get(lid,tid)) for lid in lids}
    print('tid',tid,'min',min(cnts.values()),'max',max(cnts.values()),'distinct',len(set(cnts.values())))
