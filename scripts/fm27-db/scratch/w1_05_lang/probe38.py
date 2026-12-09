exec(open('scratch/w1_05_lang/probe13.py',encoding='utf-8').read().split('tot=0')[0])
from collections import Counter
dg,bg,eg=load('lang_db_general.dat'); Eg={e['path']:e for e in eg}
def gget(lid,tid):
    e=Eg[f'lang_db_general/{lid}_{tid}.dat']; s=bg+e['offset']
    raw=zstd.ZstdDecompressor().decompressobj().decompress(dg[s:s+e['packed_size']])
    return parse(raw,tid)[0]
for lid in [2,6,7,8,10,11,12,15,16,17,18,19,21,22,24,25,30,32,58,78,1000000,1000001,1000002,1000003,1000004]:
    g=gget(lid,3)
    print(lid,len(g),'B1',sum(1 for k,v in g if v[10]==1),'S12',sum(1 for k,v in g if v[12]),'Hffff',sum(1 for k,v in g if v[11]==0xffff))
print('--- general lid8 B=1 vs B=0 first rows')
g=gget(8,3)
for k,v in g[:14]: print(k,'B',v[10],'|',v[0],'|',v[2],'|',v[4],v[5],v[6],'|',v[8],'|H',v[11])
print('--- general lid8 rows with B=1')
c=0
for k,v in g:
    if v[10]==1:
        print(k,'|',v[0],'|',v[2],'|',v[8]); c+=1
        if c>=8: break
