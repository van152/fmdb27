import json, struct, collections
from pathlib import Path
b=Path('scratch/t148/out/_t25_server.bin').read_bytes()
c=json.load(open('scratch/t66/out/census.json',encoding='utf-8'))
col=c['sides']['server']['collections']['+0xc0']
cnt=collections.Counter(); vals=collections.Counter(); lanehist=collections.Counter()
samples=collections.defaultdict(list)
for ev in col:
    for it in ev[6]:
        at,end=it[0],it[1]
        p=at; ot=b[p]; ver=b[p+1]; m=struct.unpack_from("<I",b,p+2)[0]; p+=6
        assert p+12*m==end,(at,end,m)
        for k in range(m):
            inn=b[p:p+12]
            cnt[(ot,inn[0],inn[1],inn[2],inn[3])]+=1
            v0,v1=struct.unpack_from('<II',inn,4)
            vals[(inn[1],v0==0xffffffff,v1==0xffffffff)]+=1
            lanehist[(ot,inn[1])]+=1
            if len(samples[(ot,inn[1])])<2: samples[(ot,inn[1])].append(inn.hex())
            p+=12
print('outer-tag/inner-byte1 histogram:')
for k in sorted(lanehist): print(' ',k,lanehist[k])
print('byte0/2/3 triples:',sorted(collections.Counter((k[1],k[3],k[4]) for k in cnt.elements()).items())[:40])
print('samples:')
for k in sorted(samples): print(' ',k,samples[k])
