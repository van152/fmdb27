exec(open('scratch/w1_05_lang/probe13.py',encoding='utf-8').read().split('tot=0')[0])
from collections import Counter, defaultdict
d,base,ents=load('lang_db.dat'); E={e['path']:e for e in ents}
dg,bg,eg=load('lang_db_general.dat'); Eg={e['path']:e for e in eg}
def get(lid,tid):
    e=E[f'lang_db/{lid}_{tid}.dat']; s=base+e['offset']
    raw=zstd.ZstdDecompressor().decompressobj().decompress(d[s:s+e['packed_size']])
    return dict(parse(raw,tid)[0])
def gget(lid,tid):
    e=Eg[f'lang_db_general/{lid}_{tid}.dat']; s=bg+e['offset']
    raw=zstd.ZstdDecompressor().decompressobj().decompress(dg[s:s+e['packed_size']])
    return dict(parse(raw,tid)[0])
en=get(8,3); gen=get(8,3)
print('B agreement lang_db vs general for 394 shared keys:', Counter((en[k][10],g[10]) for k,g in gen.items()))
# names duplicated with different B
byname=defaultdict(list)
for k,v in en.items(): byname[v[0]].append((k,v[10],v[11]))
dup=[(n,l) for n,l in byname.items() if len(l)>1 and len(set(b for _,b,_ in l))>1]
print('names with both B=0 and B=1:',len(dup), dup[:5])
for n,l in dup[:3]:
    print('  ',n,l)
print('--- 23502101 all rows with that name')
for k,v in en.items():
    if 'Caroline Hill' in v[0]: print(k,v[10],v[0],v[2],v[4])
