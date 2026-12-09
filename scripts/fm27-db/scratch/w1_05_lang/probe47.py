exec(open('scratch/w1_05_lang/probe46.py',encoding='utf-8').read().split("en=get(8,3)")[0])
from collections import Counter
en=get(8,3); gen=get(8,3)
c=Counter()
for k,v in en.items():
    n=v[0].lower()
    if 'women' in n or 'ladies' in n or 'féminin' in n or 'feminin' in n or 'frauen' in n:
        c[v[10]]+=1
print('women-named rows B distribution',c)
# B=1 without women keyword sample of 20
n=0
for k,v in en.items():
    if v[10]==1 and 'women' not in v[0].lower() and n<20:
        print(k, v[0],'|',v[2],'|',v[4]); n+=1
print('--- B=1 key ranges summary')
b1=sorted(k for k,v in en.items() if v[10]==1)
import itertools
runs=[]
for k,g in itertools.groupby(enumerate(b1),lambda t:t[1]-t[0]):
    g=list(g); runs.append((g[0][1],g[-1][1],len(g)))
print(len(runs),'runs; largest:',sorted(runs,key=lambda r:-r[2])[:10])
