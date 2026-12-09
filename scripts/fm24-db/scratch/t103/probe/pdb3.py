import sys, struct
sys.path.insert(0, r'<work-root>/fm24/tools/python')
import zstandard as zstd
raw=open('scratch/data/people_db.dat','rb').read()
i=raw.find(b'\x28\xb5\x2f\xfd')
out=bytearray(); data=raw[i:]
while data[:4]==b'\x28\xb5\x2f\xfd':
    o=zstd.ZstdDecompressor().decompressobj(); out+=o.decompress(data)
    if not o.eof: break
    data=o.unused_data
    if not data: break
p=bytes(out)
for o in range(0,0x120,16):
    print('%04x'%o, p[o:o+16].hex(' '), ''.join(chr(c) if 32<=c<127 else '.' for c in p[o:o+16]))
