import struct
from pathlib import Path

class R:
 def __init__(self,d,le=True):
  self.d=d;self.p=0;self.le=le;self.e='<' if le else '>'
 def u8(self):v=self.d[self.p];self.p+=1;return v
 def i16(self):v=struct.unpack_from(self.e+'h',self.d,self.p)[0];self.p+=2;return v
 def u16(self):v=struct.unpack_from(self.e+'H',self.d,self.p)[0];self.p+=2;return v
 def i32(self):v=struct.unpack_from(self.e+'i',self.d,self.p)[0];self.p+=4;return v
 def u32(self):v=struct.unpack_from(self.e+'I',self.d,self.p)[0];self.p+=4;return v
 def i64(self):v=struct.unpack_from(self.e+'q',self.d,self.p)[0];self.p+=8;return v
 def u64(self):v=struct.unpack_from(self.e+'Q',self.d,self.p)[0];self.p+=8;return v
 def be32(self):v=struct.unpack_from('>I',self.d,self.p)[0];self.p+=4;return v
 def cstr(self):s=self.p;e=self.d.index(b'\0',s);self.p=e+1;return self.d[s:e].decode('utf8','replace')
 def skip(self,n):self.p+=n

def parse(d,verbose=False):
 r=R(d)
 r.skip(20);meta=r.be32();r.skip(4);fs=r.be32();r.skip(4);dataoff=r.be32()
 r.skip(16)
 unity=r.cstr();platform=r.i32();ett=r.u8();tc=r.i32()
 if verbose: print('HEAD meta',meta,'fs',fs,'dataoff',dataoff,'unity',unity,'plat',platform,'ett',ett,'types',tc,'at',r.p)
 types=[]
 for t in range(tc):
  ts=r.p;cls=r.i32();stripped=r.u8();script=r.i16();oldhash=d[r.p:r.p+16];r.skip(16)
  nc=r.i32();sb=r.i32();nodes=[]
  for i in range(nc):
   v=r.u16();l=r.u8();fl=r.u8();to=r.u32();no=r.u32();bs=r.i32();idx=r.i32();mf=r.u32();ref=r.u64()
   nodes.append((v,l,fl,to,no,bs,idx,mf,ref))
  strs=d[r.p:r.p+sb];r.p+=sb
  def cstr(off):
   if off&0x80000000: off=len(strs)-(off&0x7fffffff)
   if off<0 or off>=len(strs): return None
   return strs[off:strs.index(b'\0',off)].decode('utf8','replace')
  types.append(dict(offset=ts,cls=cls,stripped=stripped,script=script,hash=oldhash.hex(),nodes=nodes,strs=strs,cstr=cstr))
  if verbose: print(' TYPE',t,'at',ts,'cls',cls,'script',script,'nodes',nc,'str',sb,'end',r.p,'root',cstr(nodes[0][3]) if nodes else '?')
 objc=r.i32()
 if verbose: print(' OBJECTS',objc,'at',r.p-4)
 objs=[]
 for i in range(objc):
  s=r.p;pid=r.i64();st=r.i32();sz=r.u32();ty=r.i32()
  objs.append(dict(offset=s,pid=pid,byteStart=st,byteSize=sz,typeIndex=ty))
  if verbose and i<20:print(' OBJ',i,'off',s,'pid',hex(pid),'st',st,'sz',sz,'ty',ty)
 stc=r.i32();sts=[]
 for i in range(stc):
  s=r.p;fid=r.i32();path=r.i64();sts.append((fid,path))
 extc=r.i32();exts=[]
 for i in range(extc):
  s=r.p;te=r.cstr();guid=d[r.p:r.p+16];r.skip(16);ty=r.i32();path=r.cstr();exts.append((te,guid.hex(),ty,path))
 if verbose: print(' stc',stc,'extc',extc,'META END',r.p,'expected meta',meta,'dataoff',dataoff,'filesize',fs,len(d))
 return dict(meta=meta,fs=fs,dataoff=dataoff,unity=unity,platform=platform,ett=ett,types=types,objs=objs,sts=sts,exts=exts,meta_end=r.p)

for p in [Path('tracks/t11_unity_serialized/cab_sample.bin'),Path(r'<steam-lib>/steamapps/common/Football Manager 27\fm_Data\globalgamemanagers.assets'),Path(r'<steam-lib>/steamapps/common/Football Manager 27\fm_Data\resources.assets'),Path(r'<steam-lib>/steamapps/common/Football Manager 27\fm_Data\sharedassets0.assets')]:
 print('\n===',p.name,p.stat().st_size)
 try: parse(p.read_bytes(),True)
 except Exception as e: print('ERR',repr(e))
