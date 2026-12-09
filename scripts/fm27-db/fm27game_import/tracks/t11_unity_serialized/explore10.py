import struct
from pathlib import Path
d=Path('tracks/t11_unity_serialized/cab_sample.bin').read_bytes()
o=48; o=d.index(b'\0',o)+1
plat=struct.unpack_from('>i',d,o)[0];o+=4
ett=d[o];o+=1
tc=struct.unpack_from('<i',d,o)[0];o+=4
print('platform',plat,'ett',ett,'types',tc)
def cstr(buf,off):
    if off==0xffffffff: return None
    if off & 0x80000000:
        x=off&0x7fffffff
        start=len(buf)-x
        end=buf.index(b'\0',start)
        return buf[start:end].decode('utf8',errors='replace')
    end=buf.index(b'\0',off)
    return buf[off:end].decode('utf8',errors='replace')
for t in range(tc):
    ts=o
    cls=struct.unpack_from('<i',d,o)[0];o+=4
    stripped=d[o];o+=1
    script=struct.unpack_from('<h',d,o)[0];o+=2
    oldhash=d[o:o+16];o+=16
    nc=struct.unpack_from('<i',d,o)[0];o+=4
    sb=struct.unpack_from('<i',d,o)[0];o+=4
    nodes=[]
    for i in range(nc):
        ver=struct.unpack_from('<H',d,o)[0];o+=2
        lev=d[o];o+=1
        fl=d[o];o+=1
        toff=struct.unpack_from('<I',d,o)[0];o+=4
        noff=struct.unpack_from('<I',d,o)[0];o+=4
        bs=struct.unpack_from('<i',d,o)[0];o+=4
        idx=struct.unpack_from('<i',d,o)[0];o+=4
        mf=struct.unpack_from('<I',d,o)[0];o+=4
        ref=struct.unpack_from('<Q',d,o)[0];o+=8
        nodes.append((ver,lev,fl,toff,noff,bs,idx,mf,ref))
    strs=d[o:o+sb];o+=sb
    print(f'\nTYPE {t} off={ts} class={cls} stripped={stripped} script={script} hash={oldhash.hex()} nodes={nc} strbytes={sb} next={o}')
    for i,n in enumerate(nodes[:25]): print(f' {i:2}: ver={n[0]:2} lev={n[1]} fl={n[2]:02x} type={cstr(strs,n[3])!r:28} name={cstr(strs,n[4])!r:28} size={n[5]:6} idx={n[6]:2} meta={n[7]:08x} ref={n[8]:016x}')
    print(' strings:',repr(strs[:300]))
print('\nAFTER TYPES',o,d[o:o+120].hex(' '))
