exec(open('scratch/w1_05_lang/probe13.py',encoding='utf-8').read().split('tot=0')[0])
d,base,ents=load('lang_db_general.dat'); E={e['path']:e for e in ents}
e=E['lang_db_general/2_3.dat']; s=base+e['offset']; orig=d[s:s+e['packed_size']]
raw=zstd.ZstdDecompressor().decompressobj().decompress(orig)
print('orig',len(orig),orig[:12].hex(' '),'raw',len(raw))
found=[]
for lvl in range(1,23):
  for ck in (False,True):
    for cs in (False,True):
      f=zstd.ZstdCompressor(level=lvl,write_checksum=ck,write_content_size=cs).compress(raw)
      if f==orig: found.append((lvl,ck,cs))
      elif len(f)==len(orig) and lvl<=5: print(' same len',lvl,ck,cs,f[:12].hex())
print('found',found)
f=zstd.ZstdCompressor(level=3,write_checksum=False,write_content_size=False).compress(raw)
print('lvl3 no ck',len(f),f[:12].hex(' '))
