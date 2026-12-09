import struct, zstandard as zstd
exec(open('scratch/w1_05_lang/probe6.py',encoding='utf-8').read().split('for nm in')[0])
d,base,ents=load('lang_db.dat')
for e in ents:
    m=e['path'].rsplit('/',1)[1]
    if not m.endswith('_3.dat'): continue
    s=base+e['offset']
    raw=zstd.ZstdDecompressor().decompressobj().decompress(d[s:s+e['packed_size']])
    try:
        n,diff=dec(raw,3)
        if diff!=0: print(e['path'],'diff',diff)
    except Exception as ex:
        print(e['path'],len(raw),'FAIL',ex)
