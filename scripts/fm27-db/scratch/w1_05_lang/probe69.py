exec(open('scratch/w1_05_lang/probe46.py',encoding='utf-8').read().split("en=get(8,3)")[0])
lids=[2,6,7,8,10,11,12,15,16,17,18,19,21,22,24,25,30,32,58,78,1000000,1000001,1000002,1000003,1000004]
for lid in lids:
    print(lid, len(get(lid,9)), len(get(lid,19)))
k8=set(get(8,9)); k2=set(get(2,9))
print('2 minus 8:',sorted(k2-k8)[:10], len(k2-k8))
print('8 minus 2:',sorted(k8-k2)[:10], len(k8-k2))
d2=get(2,9)
print('extra keys sample:', [(k,d2[k][0]) for k in sorted(k2-k8)[:6]])
