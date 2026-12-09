exec(open('scratch/w1_05_lang/probe46.py',encoding='utf-8').read().split("en=get(8,3)")[0])
from collections import Counter, defaultdict
en=get(8,3); zh=get(1000002,3)
byname=defaultdict(list)
for k,v in en.items(): byname[v[0]].append(k)
# S12 rows: do they have a sibling row with different B?
c=Counter()
for k,v in en.items():
    if not v[12]: continue
    sib=[x for x in byname[v[0]] if x!=k]
    c[(v[10], bool(sib), tuple(sorted(set(en[x][10] for x in sib))))]+=1
print('S12 rows sibling analysis:',c)
# B=1 & S12 rows sample
n=0
for k,v in en.items():
    if v[10]==1 and v[12]:
        print('B1S12',k,v[0],'|',v[2],'|S12',v[12],'|zh',zh[k][0] if k in zh else None); n+=1
        if n>=10: break
print('--- S12 rows whose B=0 and S12 != S0,S2,S4 (39) full list w/ zh')
for k,v in en.items():
    if v[12] and v[12] not in (v[0],v[2],v[4]):
        print(k,v[0],'|S12',v[12],'|zh',zh[k][0] if k in zh else None)
