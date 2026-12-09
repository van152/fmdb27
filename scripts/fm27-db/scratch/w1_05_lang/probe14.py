exec(open('scratch/w1_05_lang/probe13.py',encoding='utf-8').read().split('tot=0')[0])
d,base,ents=load('lang_db.dat'); E={e['path']:e for e in ents}
def get(path):
    e=E[path]; s=base+e['offset']
    raw=zstd.ZstdDecompressor().decompressobj().decompress(d[s:s+e['packed_size']])
    return parse(raw,3)[0]
en=dict(get('lang_db/2_3.dat')); zh=dict(get('lang_db/1000002_3.dat'))
for k in list(en)[:12]:
    print(k, en[k])
print('--- zh')
for k in list(zh)[:6]: print(k, zh[k])
print('--- rows with S12 in en')
c=0
for k,v in en.items():
    if v[12]: print(k, v); c+=1
    if c>8: break
