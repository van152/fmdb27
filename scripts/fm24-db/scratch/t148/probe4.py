import json, struct, collections
from pathlib import Path
b=Path('scratch/t148/out/_t25_server.bin').read_bytes()
c=json.load(open('scratch/t66/out/census.json',encoding='utf-8'))
col=c['sides']['server']['collections']['+0xc0']
recs=[]
for ev in col:
    for it in ev[6]:
        at,end=it[0],it[1]
        p=at; tag=b[p]; ver=b[p+1]; m=struct.unpack_from('<I',b,p+2)[0]; p+=6
        assert p+12*m==end,(at,end,m)
        for k in range(m):
            recs.append((tag,ver,b[p:p+12])); p+=12
print('n recs',len(recs))
alive=[r for r in recs if struct.unpack_from('<II',r[2],4)!=(0xffffffff,0xffffffff)]
print('live',len(alive))
for t,v,r in alive[:25]:
    a,bb=struct.unpack_from('<II',r,4)
    print(t,v,r.hex(),'b0..3',r[0],r[1],r[2],r[3],'u32',a,bb)
print('---- hist of b1..b3 for live')
print(collections.Counter((r[2][1],) for r in alive))
print(collections.Counter((r[2][1],r[2][3]) for r in alive).most_common(20))
