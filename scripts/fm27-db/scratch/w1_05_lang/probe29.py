exec(open('scratch/w1_05_lang/probe13.py',encoding='utf-8').read().split('tot=0')[0])
from collections import Counter
d,base,ents=load('lang_db.dat'); E={e['path']:e for e in ents}
def get(lid,tid):
    e=E[f'lang_db/{lid}_{tid}.dat']; s=base+e['offset']
    raw=zstd.ZstdDecompressor().decompressobj().decompress(d[s:s+e['packed_size']])
    return parse(raw,tid)[0]
en=dict(get(8,3)); zh=dict(get(1000002,3)); ko=dict(get(17,3)); es=dict(get(24,3))
c=Counter()
for k,v in en.items():
    c['S12==S0']+= v[12]==v[0]
    c['S12==S2']+= v[12]==v[2]
    c['S12==S4']+= v[12]==v[4]
    c['S12_nonempty']+= bool(v[12])
print(c)
print('--- zh S12 samples with en counterpart')
n=0
for k,v in zh.items():
    if v[12] and n<15:
        e=en[k]; print(k,'|EN',e[0],'|',e[2],'||ZH',v[0],'|',v[2],'|S12',v[12]); n+=1
print('--- ko S12 rows count', sum(1 for v in ko.values() if v[12]), 'es', sum(1 for v in es.values() if v[12]))
for k,v in list(ko.items()):
    if v[12]: print('KO',k,v[0],'|',v[12])
    if k>0 and v[12] and False: break
