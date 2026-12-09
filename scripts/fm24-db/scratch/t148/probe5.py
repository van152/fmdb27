import json, struct, collections
from pathlib import Path
b=Path('scratch/t148/out/_t25_server.bin').read_bytes()
c=json.load(open('scratch/t66/out/census.json',encoding='utf-8'))
col=c['sides']['server']['collections']['+0xc0']
cat_lane=collections.Counter(); b2=collections.Counter(); b3=collections.Counter()
maxv=collections.Counter(); minv=collections.Counter()
per=[]
for ev in col:
    for it in ev[6]:
        at,end=it[0],it[1]
        p=at; tag=b[p]; cat=b[p+1]; m=struct.unpack_from('<I',b,p+2)[0]; p+=6
        assert p+12*m==end
        for k in range(m):
            r=b[p:p+12]; p+=12
            lane,b2v,b3v=r[1],r[2],r[3]
            mx,mn=struct.unpack_from('<II',r,4)
            cat_lane[(cat,lane)]+=1; b2[(lane,b2v)]+=1; b3[(lane,b3v)]+=1
            maxv[(lane,mx)]+=1; minv[(lane,mn)]+=1
print('cat,lane:', sorted(cat_lane.items()))
print()
for k in sorted(b2): print('lane,b2',k,b2[k])
print()
for k in sorted(b3): print('lane,b3',k,b3[k])
print()
print('sentinels max:', {k:v for k,v in sorted(maxv.items()) if k[1] in (0xffffffff,0,99,255)})
print('sentinels min:', {k:v for k,v in sorted(minv.items()) if k[1] in (0xffffffff,0,99,255)})
print('max value sample:', sorted(maxv.items())[:15])
print('min value sample:', sorted(minv.items())[:15])
