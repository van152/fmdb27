exec(open('scratch/w1_05_lang/probe46.py',encoding='utf-8').read().split("en=get(8,3)")[0])
from collections import Counter, defaultdict
en=get(8,3); zh=get(1000002,3)
byname=defaultdict(list)
for k,v in en.items(): byname[v[0]].append(k)
c=Counter()
for k,v in en.items():
    dup=len(byname[v[0]])>1
    c[(v[10],dup)]+=1
print('B vs dup-name:',c)
# For B=1 with unique name, are they >=2e9 (women) ?
uniq=[(k,v) for k,v in en.items() if v[10]==1 and len(byname[v[0]])==1]
print('B=1 unique-name rows',len(uniq))
print('  key>=2e9:',sum(1 for k,v in uniq if k>=2_000_000_000))
for k,v in uniq[:10]: print('   ',k,v[0],'|zh',zh[k][0] if k in zh else None)
# B=1 rows: how many have UID>=2e9 (women range in FM27)
b1=[k for k,v in en.items() if v[10]==1]
print('B=1 total',len(b1),'>=2e9',sum(1 for k in b1 if k>=2_000_000_000))
# of the >=2e9 rows, B=0 ones: what are they
b0big=[k for k,v in en.items() if v[10]==0 and k>=2_000_000_000]
print('B=0 & >=2e9',len(b0big))
for k in b0big[:10]:
    print('   ',k,en[k][0],'|zh',zh[k][0] if k in zh else None)
