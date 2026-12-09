exec(open('scratch/w1_05_lang/probe46.py',encoding='utf-8').read().split("en=get(8,3)")[0])
from collections import Counter, defaultdict
en=get(8,3); zh=get(1000002,3)
# S4 (3-letter code) empty vs B
c=Counter()
for k,v in en.items():
    c[(v[10], 'S4_empty' if not v[4] else 'S4_set', 'S5_empty' if not v[5] else 'S5_set', 'S6_empty' if not v[6] else 'S6_set')]+=1
for k in sorted(c): print(k,c[k])
# duplicate name pairs
byname=defaultdict(list)
for k,v in en.items(): byname[v[0]].append(k)
pairs=[]
for n,ks in byname.items():
    b0=[k for k in ks if en[k][10]==0]; b1=[k for k in ks if en[k][10]==1]
    if b0 and b1: pairs.append((n,b0,b1))
print('name pairs with both B:',len(pairs))
n_women=0
for n,b0,b1 in pairs:
    z=[zh[k][0] for k in b1 if k in zh and '女' in (zh[k][0] or '')]
    if z: n_women+=1
print('  of those, zh B=1 name contains 女:',n_women)
print('sample pairs:')
for n,b0,b1 in pairs[:6]:
    print('  ',n,'B0',[(k,en[k][4]) for k in b0],'B1',[(k,en[k][4], zh[k][0] if k in zh else None) for k in b1])
