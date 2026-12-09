import json, struct, collections
from pathlib import Path
b=Path('scratch/t148/out/_t25_server.bin').read_bytes()
c=json.load(open('scratch/t66/out/census.json',encoding='utf-8'))
col=c['sides']['server']['collections']
c8=col['+0xe8']; c100=col['+0x100']
u16=collections.Counter(); a=collections.Counter(); bb=collections.Counter(); n=0
for e in c8:
    for it in e[6]:
        at,end=it[0],it[1]; d=b[at:end]
        u16[struct.unpack_from('<H',d,5)[0]]+=1
        a[d[7]]+=1; bb[d[8]]+=1; n+=1
print('+0xe8 n',n,'u16 top',u16.most_common(12),'distinct',len(u16))
print('  b7',a.most_common(8),'b8',bb.most_common(8))
v=collections.Counter(); w=collections.Counter()
for e in c100:
    for it in e[6]:
        at,end=it[0],it[1]; d=b[at:end]
        v[d[0]]+=1; w[(struct.unpack_from('<H',d,1)[0],struct.unpack_from('<H',d,3)[0])]+=1
print('+0x100 b0',v.most_common(10),'pairs top',w.most_common(8),'distinct',len(w))
