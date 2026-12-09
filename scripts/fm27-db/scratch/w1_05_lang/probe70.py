exec(open('scratch/w1_05_lang/probe46.py',encoding='utf-8').read().split("en=get(8,3)")[0])
d2=get(2,9); d8=get(8,9); d16=get(16,9); d1003=get(1000003,9)
extra=sorted(set(d2)-set(d8))
print('extra',len(extra),'min',extra[0],'max',extra[-1])
for k in extra[:6]:
    print(k,'AR',d2[k][0],'| JA',d16[k][0] if k in d16 else None,'| ZH-T',d1003[k][0] if k in d1003 else None)
print('en keys max',max(d8))
# check whether the extra keys' values look like women's national teams: compare with base 251 names
print('sample base',[(k,d8[k][0]) for k in list(d8)[:3]])
