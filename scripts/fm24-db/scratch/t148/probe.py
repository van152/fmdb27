import sys, json, struct
from pathlib import Path
sys.path.insert(0,'scripts')
import fm24_config as cfg
sys.path.insert(0, str(cfg.VENDOR_DIR))
import zstandard as z

def inflate(data):
    f=z.ZstdDecompressor().decompressobj(); out=f.decompress(data)
    assert f.eof
    return out, len(data)-len(f.unused_data)

def members(blob, side, want):
    toc,base = struct.unpack_from('<QQ', blob, 17)
    raw,_ = inflate(blob[toc+9:])
    p=0
    def pull(w):
        nonlocal p
        v=raw[p:p+w]; p+=w; return v
    def txt(): return pull(struct.unpack_from('<I',pull(4))[0]).decode('utf-8')
    recs={}
    def tree(parent):
        folder = parent/txt()
        for _ in range(struct.unpack_from('<I',pull(4))[0]):
            name=(folder/(txt()+txt())).as_posix()
            a,w,n,_,_ = struct.unpack_from('<5Q', pull(40))
            recs[name]=[base+a,w,n]
        for _ in range(struct.unpack_from('<I',pull(4))[0]):
            tree(folder)
    from pathlib import PurePosixPath
    tree(PurePosixPath())
    out={}
    for name in want:
        a,w,n = recs[f'{side}_db/{name}']
        end=a+w
        while a<end:
            b,k=inflate(blob[a:end]); a+=k
            if len(b)==n: out[name]=b
    return out, recs

blob=Path(cfg.DATA_DIR)/'server_db.dat'
data=members(blob.read_bytes(),'server',['table_25.dat'])[0]
b=data['table_25.dat']
print('payload',len(b),'count',struct.unpack_from('<I',b,8)[0])
Path('scratch/t148/out/_t25_server.bin').write_bytes(b)
