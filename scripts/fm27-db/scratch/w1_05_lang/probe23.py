exec(open('scratch/w1_05_lang/probe13.py',encoding='utf-8').read().split('tot=0')[0])
from collections import Counter
d,base,ents=load('lang_db.dat'); E={e['path']:e for e in ents}
def get(lid,tid):
    e=E[f'lang_db/{lid}_{tid}.dat']; s=base+e['offset']
    raw=zstd.ZstdDecompressor().decompressobj().decompress(d[s:s+e['packed_size']])
    return parse(raw,tid)[0]
n9=get(8,9); keys=[k for k,_ in n9]; idx={k:i for i,k in enumerate(keys)}
print('England 765 ordinal',idx.get(765),'Spain 796',idx.get(796),'Germany',idx.get(776))
rows=get(8,3); byk=dict(rows)
for k in (679,1736,915,602):
    print(k, byk[k][0], 'H',byk[k][11], '-> nation', keys[byk[k][11]] if byk[k][11]<len(keys) else None)
# H ordinal consistency across all
bad=0; ok=0
for k,v in rows:
    if v[11]==0xffff: continue
    if v[11]<len(keys): ok+=1
    else: bad+=1
print('H in range',ok,'out',bad)
# check S12 rows in english: are they transliteration? print 15
c=0
for k,v in rows:
    if v[12]:
        print(k, repr(v[0]), '|', repr(v[2]), '|S12', repr(v[12]))
        c+=1
        if c>=15: break
print('--- general t3 B/H/S values')
dg,bg,eg=load('lang_db_general.dat'); Eg={e['path']:e for e in eg}
e=Eg['lang_db_general/2_3.dat']; s=bg+e['offset']
raw=zstd.ZstdDecompressor().decompressobj().decompress(d[s:s+e['packed_size']])
g=parse(raw,3)[0]
print(len(g))
for k,v in g[:6]: print(k,v)
print(Counter(v[10] for k,v in g), Counter('ffff' if v[11]==0xffff else 'v' for k,v in g), Counter('empty' if v[12]=='' else 'text' for k,v in g))
