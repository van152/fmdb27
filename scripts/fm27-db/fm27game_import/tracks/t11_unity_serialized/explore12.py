import struct
from pathlib import Path

class R:
 def __init__(self,d):self.d=d;self.p=0
 def u8(self):v=self.d[self.p];self.p+=1;return v
 def i16(self):v=struct.unpack_from('<h',self.d,self.p)[0];self.p+=2;return v
 def u16(self):v=struct.unpack_from('<H',self.d,self.p)[0];self.p+=2;return v
 def i32(self):v=struct.unpack_from('<i',self.d,self.p)[0];self.p+=4;return v
 def u32(self):v=struct.unpack_from('<I',self.d,self.p)[0];self.p+=4;return v
 def i64(self):v=struct.unpack_from('<q',self.d,self.p)[0];self.p+=8;return v
 def u64(self):v=struct.unpack_from('<Q',self.d,self.p)[0];self.p+=8;return v
 def be32(self):v=struct.unpack_from('>I',self.d,self.p)[0];self.p+=4;return v
 def be64(self):v=struct.unpack_from('>Q',self.d,self.p)[0];self.p+=8;return v
 def cstr(self):s=self.p;e=self.d.index(b'\0',s);self.p=e+1;return self.d[s:e].decode('utf8','replace')
 def skip(self,n):self.p+=n

def parse(d,debug=True):
 r=R(d)
 metadata=r.be32();filesize=r.be64();version=r.be32();dataoffset=r.be64()
 endianess=d[r.p];r.skip(4)
 unity=r.cstr();platform=r.i32();ett=r.u8();tc=r.i32()
 if debug: print('HEAD meta',metadata,'fs',filesize,'ver',version,'dataoff',dataoffset,'endian',endianess,'unity',unity,'platform',platform,'ett',ett,'types',tc,'at',r.p)
 types=[]
 for t in range(tc):
  ts=r.p
  cls=r.i32();stripped=r.u8();script=r.i16();oldhash=d[r.p:r.p+16];r.skip(16)
  nc=r.i32();sb=r.i32()
  nodes=[]
  for i in range(nc):
   v=r.u16();l=r.u8();fl=r.u8();to=r.u32();no=r.u32();bs=r.i32();idx=r.i32();mf=r.u32();ref=r.u64()
   nodes.append((v,l,fl,to,no,bs,idx,mf,ref))
  strs=d[r.p:r.p+sb];r.p+=sb
  # string refs are relative to the type-specific string table END (0x80000000 flag)
  def cstr(off):
   if off&0x80000000: off=len(strs)-(off&0x7fffffff)
   if off<0 or off>=len(strs): return None
   return strs[off:strs.index(b'\0',off)].decode('utf8','replace')
  types.append(dict(offset=ts,cls=cls,stripped=stripped,script=script,hash=oldhash.hex(),nodes=nodes,strs=strs,cstr=cstr))
  if debug: print(' TYPE',t,'at',ts,'class',cls,'stripped',stripped,'script',script,'hash',oldhash.hex()[:16],'nodes',nc,'strings',sb,'end',r.p,'root',cstr(nodes[0][3]) if nodes else '?')
 objcount=r.i32()
 if debug: print(' OBJECTS',objcount,'at',r.p-4)
 objs=[]
 for i in range(objcount):
  s=r.p;pid=r.i64();st=r.i32();sz=r.u32();ty=r.i32()
  objs.append(dict(offset=s,pid=pid,byteStart=st,byteSize=sz,typeIndex=ty))
  if debug and i<30: print('  OBJ',i,'at',s,'pid',hex(pid),'start',st,'size',sz,'type',ty)
 stc=r.i32();sts=[]
 for i in range(stc):
  s=r.p;fid=r.i32();path=r.i64();sts.append((fid,path))
  if debug: print('  ST',i,'at',s,fid,hex(path))
 extc=r.i32();exts=[]
 for i in range(extc):
  s=r.p;te=r.cstr();guid=d[r.p:r.p+16];r.skip(16);ty=r.i32();path=r.cstr()
  exts.append((te,guid.hex(),ty,path))
  if debug: print('  EXT',i,'at',s,te,guid.hex(),ty,path)
 if debug: print('META END',r.p,'expected',metadata,'dataoffset',dataoffset,'filesize',len(d))
 return types,objs,sts,exts,r.p

if __name__=='__main__':
 import sys
 p=Path(sys.argv[1])
 print(p.name,p.stat().st_size)
 parse(p.read_bytes())
