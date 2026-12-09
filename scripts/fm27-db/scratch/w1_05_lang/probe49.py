exec(open('scratch/w1_05_lang/probe46.py',encoding='utf-8').read().split("en=get(8,3)")[0])
lids=[2,6,7,8,10,11,12,15,16,17,18,19,21,22,24,25,30,32,58,78,1000000,1000001,1000002,1000003,1000004]
T={lid:get(lid,3) for lid in lids}
for k in (170,935,1147,2201):
    print('== key',k)
    for lid in lids:
        v=T[lid].get(k)
        if v: print('  ',lid,'S0',v[0],'|S2',v[2],'|S4',v[4],'|S12',repr(v[12]),'B',v[10],'H',v[11])
