exec(open('scratch/w1_05_lang/probe14.py',encoding='utf-8').read().split("en=dict")[0])
en=dict(get('lang_db/2_3.dat')); zh=dict(get('lang_db/1000002_3.dat'))
print('--- rows with S12 text (lang 2)')
c=0
for k,v in en.items():
    if v[12]:
        print(k, v[0],'|',v[2],'|',v[8],'|B',v[10],'H',v[11],'|S12:',v[12])
        c+=1
        if c>=15: break
print('--- B10==1 rows')
c=0
for k,v in en.items():
    if v[10]==1:
        print(k,v[0],v[2],'H',v[11],repr(v[12])[:40]); c+=1
        if c>=10: break
print('--- key 170 en/zh')
print(en.get(170)); print(zh.get(170))
print('--- H distribution sample for B=1')
from collections import Counter
print(Counter(v[11] for v in en.values() if v[10]==1).most_common(5))
print(Counter(v[11] for v in en.values() if v[10]==0).most_common(5))
