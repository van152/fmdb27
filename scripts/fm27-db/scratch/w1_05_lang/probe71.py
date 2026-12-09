exec(open('scratch/w1_05_lang/probe46.py',encoding='utf-8').read().split("en=get(8,3)")[0])
lids=[2,6,7,8,10,11,12,15,16,17,18,19,21,22,24,25,30,32,58,78,1000000,1000001,1000002,1000003,1000004]
ordmap={lid:[k for k in get(lid,9)] for lid in lids}
base=ordmap[8]
bad=[]
for lid in lids:
    o=ordmap[lid]
    n=min(len(o),len(base))
    if o[:n]!=base[:n]: bad.append((lid,'prefix mismatch'))
print('ordinal prefix identity across languages:', 'ALL OK' if not bad else bad)
# H -> ordinal -> nation key: verify same nation key across langs for sample clubs
t3={lid:get(lid,3) for lid in lids}
for k in (680,1736,1708,915,676,11 if 11 else 0):
    pass
for uid in (680,1736,1708,915,676,602,630):
    row=[]
    for lid in (8,1000002,11):
        v=t3[lid].get(uid)
        if v is None: row.append((lid,None)); continue
        h=v[11]
        row.append((lid, h, ordmap[lid][h] if h<len(ordmap[lid]) else None))
    print(uid,row)
