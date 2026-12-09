import struct, zstandard as zstd
from pathlib import Path
U64=struct.Struct('<Q'); U32=struct.Struct('<I')
d=Path('<game-root>/Football Manager 27 v27.0.1/shared/data/database/db/2700/2700_fm/lang_db_general.dat').read_bytes()
print('0..40',d[:40].hex(' '))
toc=21+U64.unpack_from(d,21)[0]
print('toc',toc,'len',len(d),'tail',len(d)-toc)
o=zstd.ZstdDecompressor().decompressobj(); blob=o.decompress(d[toc+9:])
print('dirblob len',len(blob),'unused',len(o.unused_data))
p=0
def u32():
    global p
    v=U32.unpack_from(blob,p)[0]; p+=4; return v
def st():
    global p
    n=u32(); v=blob[p:p+n]; p+=n; return v
print('folder',st(), 'nfiles',u32())
for i in range(3):
    name=st(); ext=st(); vals=struct.unpack_from('<5Q',blob,p); p+=40
    print(name,ext,[hex(v) for v in vals])
print('nsubdirs',u32(),'end',p,len(blob))
