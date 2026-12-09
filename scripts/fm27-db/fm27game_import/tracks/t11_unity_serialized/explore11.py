import struct
from pathlib import Path

class R:
    def __init__(self,d): self.d=d;self.p=0
    def u8(self): v=self.d[self.p];self.p+=1;return v
    def i16(self): v=struct.unpack_from('<h',self.d,self.p)[0];self.p+=2;return v
    def u16(self): v=struct.unpack_from('<H',self.d,self.p)[0];self.p+=2;return v
    def i32(self): v=struct.unpack_from('<i',self.d,self.p)[0];self.p+=4;return v
    def u32(self): v=struct.unpack_from('<I',self.d,self.p)[0];self.p+=4;return v
    def u64(self): v=struct.unpack_from('<Q',self.d,self.p)[0];self.p+=8;return v
    def cstr(self): s=self.p;e=self.d.index(b'\0',s);self.p=e+1;return self.d[s:e].decode('utf8','replace')
    def skip(self,n): self.p+=n

def parse(data,debug=True):
    r=R(data)
    h0=r.u32(); f0=r.u32(); ver=r.u32(); d0=r.u32()
    endian=r.u8();res=r.skip(3)
    meta=r.u32();fs=r.u32();do=r.u32()
    unk=data[r.p:r.p+16];r.skip(16)
    unity=r.cstr();plat=r.i32();ett=r.u8();tc=r.i32()
    if debug: print('HEAD',h0,f0,ver,d0,endian,meta,fs,do,unk.hex(),unity,plat,ett,tc,'at',r.p)
    types=[]
    for t in range(tc):
        ts=r.p
        cls=r.i32();stripped=r.u8();script=r.i16();oldhash=data[r.p:r.p+16];r.skip(16)
        nc=r.i32();sb=r.i32()
        nodes=[]
        for i in range(nc):
            v=r.u16();l=r.u8();fl=r.u8();to=r.u32();no=r.u32();bs=r.i32();idx=r.i32();mf=r.u32();ref=r.u64()
            nodes.append((v,l,fl,to,no,bs,idx,mf,ref))
        strbuf=data[r.p:r.p+sb];r.p+=sb
        csc=r.i32()
        commons=[]
        for i in range(csc):
            ln=r.i32();commons.append(data[r.p:r.p+ln]);r.p+=ln
        types.append(dict(offset=ts,cls=cls,stripped=stripped,script=script,hash=oldhash.hex(),nodes=nodes,strbuf=strbuf,commons=commons))
        if debug: print(' TYPE',t,'off',ts,'cls',cls,'script',script,'nodes',nc,'sb',sb,'commons',csc,'end',r.p)
    objcount=r.i32()
    if debug: print(' objcount',objcount,'at',r.p-4)
    objs=[]
    for i in range(objcount):
        s=r.p;pid=r.u64();st=r.i32();sz=r.u32();ty=r.i32()
        objs.append((pid,st,sz,ty))
        if debug and i<20: print('  OBJ',i,'off',s,'pid',pid,'byteStart',st,'size',sz,'type',ty)
    stc=r.i32()
    sts=[]
    for i in range(stc):
        s=r.p;fid=r.i32();path=r.u64();sts.append((fid,path))
        if debug: print('  ST',i,'off',s,fid,path)
    extc=r.i32()
    exts=[]
    for i in range(extc):
        s=r.p;te=r.cstr();guid=data[r.p:r.p+16];r.skip(16);ty=r.i32();path=r.cstr()
        exts.append((te,guid.hex(),ty,path))
        if debug: print('  EXT',i,'off',s,te,guid.hex(),ty,path)
    return dict(header=dict(ver=ver,meta=meta,fs=fs,dataOffset=do,unity=unity,platform=plat,ett=ett,tc=tc),types=types,objs=objs,sts=sts,exts=exts,end=r.p)

if __name__=='__main__':
 import sys
 p=Path(sys.argv[1] if len(sys.argv)>1 else 'tracks/t11_unity_serialized/cab_sample.bin')
 d=p.read_bytes()
 parse(d)
