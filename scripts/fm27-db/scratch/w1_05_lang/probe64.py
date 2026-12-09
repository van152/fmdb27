exec(open('scratch/w1_05_lang/probe46.py',encoding='utf-8').read().split("en=get(8,3)")[0])
lids=[2,6,7,8,10,11,12,15,16,17,18,19,21,22,24,25,30,32,58,78,1000000,1000001,1000002,1000003,1000004]
T25={lid:get(lid,25) for lid in lids}
for k in (67,68,1301422,1301423,11,22,32):
    print('== comp',k)
    for lid in (8,1000002,1000003,16,17,24,10,21):
        v=T25[lid].get(k)
        print('  ',lid, v[0] if v else None)
