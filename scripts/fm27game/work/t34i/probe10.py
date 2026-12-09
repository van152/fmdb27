import sys, struct
sys.path.insert(0,r"<fm27game>/scripts")
from t25_live_broker import connect_fm, FileLock, LOCK_PATH
PID=29412
with FileLock(LOCK_PATH):
    pid,mod,prof,mem=connect_fm(PID); base=mod.base
    def Q(va):
        b=mem.read_bytes(va,8); return struct.unpack("<Q",b)[0] if b and len(b)==8 else 0
    for label,rva in [("men",0x587B960),("women",0x587B978)]:
        beg=Q(base+rva); cnt=(Q(base+rva+8)-beg)//8
        recs=[]
        for i in range(cnt):
            t=Q(beg+i*8)
            if not t: continue
            raw=mem.read_bytes(t,0x1c0) or b""
            if len(raw)<0x1c0: continue
            gid=raw[0xb9]; g=raw[0x2f]
            P=struct.unpack_from("<Q",raw,0x170 if g==1 else 0xd8)[0]
            if not P: continue
            r=Q(P+0x108+8*gid)
            if not r or r<0x10000: continue
            buf=mem.read_bytes(r,0x8a0) or b""
            if len(buf)<0x8a0: continue
            recs.append((struct.unpack_from("<f",buf,0x274)[0],i,r,buf))
        recs=[x for x in recs if x[0]>0]
        recs.sort(key=lambda x:-x[0])
        N=len(recs); print("==",label,"N",N)
        for off in range(0,0x8a0-4,2):
            v16=[struct.unpack_from("<H",b,off)[0] for _,_,_,b in recs]
            v16s=[struct.unpack_from("<h",b,off)[0] for _,_,_,b in recs]
            v32=[struct.unpack_from("<i",b,off)[0] for _,_,_,b in recs]
            for nm,v in (("u16",v16),("i16",v16s),("i32",v32)):
                nd=all(v[k]<=v[k+1] for k in range(N-1))
                if nd and v[0]<v[-1] and v[0]<=5:
                    print("  MONO",nm,hex(off),v[:5],v[-3:])
        print("  pts range",recs[0][0],recs[-1][0])
        print("  top3",[("%.0f"%p,i) for p,i,_,_ in recs[:3]])
    mem.close()
