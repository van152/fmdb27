exec(open('scratch/w1_05_lang/probe46.py',encoding='utf-8').read().split("en=get(8,3)")[0])
from collections import Counter, defaultdict
en=get(8,3); gen=get(8,3); zh=get(1000002,3)
byname=defaultdict(list)
for k,v in en.items(): byname[v[0]].append(k)
c=Counter()
for k,v in en.items():
    dup=len(byname[v[0]])>1
    c[(v[10],dup)]+=1
print('B vs duplicate-name:',c)
# 8 women-named B=0
n=0
for k,v in en.items():
    nm=v[0].lower()
    if ('women' in nm or 'ladies' in nm) and v[10]==0 and n<8:
        print('womenB0',k,v[0],'|zh',zh.get(k,[None])[0]); n+=1
# does B=1 ever appear in a non-English language? check all languages incl general
lids=[2,6,7,8,10,11,12,15,16,17,18,19,21,22,24,25,30,32,58,78,1000000,1000001,1000002,1000003,1000004]
print('B1 per lang (lang_db):', {lid: sum(1 for v in get(lid,3).values() if v[10]) for lid in lids})
