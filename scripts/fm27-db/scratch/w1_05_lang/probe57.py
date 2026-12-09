exec(open('scratch/w1_05_lang/probe46.py',encoding='utf-8').read().split("en=get(8,3)")[0])
from collections import Counter
en=get(8,3); zh=get(1000002,3)
def band(k): return k//1000000
c=Counter()
for k,v in en.items(): c[(band(k),v[10])]+=1
tot=Counter(band(k) for k in en)
for b in sorted(tot):
    if tot[b]>500: print(b*1000000, tot[b], 'B1', c[(b,1)])
print('--- run 2000348977..2000349071')
for k in range(2000348977,2000349000): print(k,en[k][10],en[k][0],'|',en[k][8])
print('--- 2000104290..2000104300')
for k in range(2000104290,2000104300): print(k,en[k][10],en[k][0])
