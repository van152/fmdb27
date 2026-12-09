import struct
from pathlib import Path
d=Path('tracks/t11_unity_serialized/cab_sample.bin').read_bytes()
base=76+23
print('base',base,d[base:base+8].hex(' '))
nc=struct.unpack_from('<i',d,base)[0]
sb=struct.unpack_from('<i',d,base+4)[0]
print('node count',nc,'string bytes',sb)
# node layout v22: i16 version,u8 level,u8 flags,u32 typeStrOff,u32 nameStrOff,i32 byteSize,i32 index,i32 metaFlag = 24 bytes
nodes=[]
p=base+8
for i in range(nc):
 s=p
 version=struct.unpack_from('<H',d,p)[0];p+=2
 level=d[p];p+=1
 flags=d[p];p+=1
 toff=struct.unpack_from('<I',d,p)[0];p+=4
 noff=struct.unpack_from('<I',d,p)[0];p+=4
 bsize=struct.unpack_from('<i',d,p)[0];p+=4
 idx=struct.unpack_from('<i',d,p)[0];p+=4
 meta=struct.unpack_from('<i',d,p)[0];p+=4
 nodes.append(dict(version=version,level=level,flags=flags,toff=toff,noff=noff,size=bsize,idx=idx,meta=meta))
 if i<8: print(i,'off',s,'ver',version,'lev',level,'fl',hex(flags),'type',hex(toff),'name',hex(noff),'size',bsize,'idx',idx,'meta',hex(meta))
print('nodes end',p,'string start',p,'expected string end',p+sb)
strs=d[p:p+sb]
def cs(off):
 if off==0xffffffff: return None
 return strs[off:strs.index(b'\0',off)].decode('utf8',errors='replace')
for i,n in enumerate(nodes[:20]): print(i,cs(n['toff']),cs(n['noff']))
print('after strings',p+sb,d[p+sb:p+sb+120].hex(' '))
print('string tail',repr(strs[-200:]))
