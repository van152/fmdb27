import sys, struct
sys.path.insert(0,r"<fm27game>/scripts")
from t25_live_broker import connect_fm, FileLock, LOCK_PATH
PID=29412
with FileLock(LOCK_PATH):
    pid,mod,prof,mem=connect_fm(PID); base=mod.base
    def Q(va):
        b=mem.read_bytes(va,8); return struct.unpack("<Q",b)[0] if b and len(b)==8 else 0
    beg=Q(base+0x587B978); cnt=(Q(base+0x587B980)-beg)//8
    recs=[]
    for i in range(cnt):
        t=Q(beg+i*8)
        if not t: continue
        raw=mem.read_bytes(t,0x1c0) or b""
        if len(raw)<0x1c0: continue
        r=Q(struct.unpack_from("<Q",raw,0x170)[0]+8)
        if not r: continue
        nid=struct.unpack_from("<I",raw,0x18)[0] if len(raw)>=0x1c else 0
        buf=mem.read_bytes(r,0x8a0) or b""
        if len(buf)<0x8a0: continue
        recs.append((struct.unpack_from("<f",buf,0x274)[0],i,r,buf,nid))
    recs.sort(key=lambda x:-x[0])
    N=len(recs); print("N",N)
    for off in range(0,0x8a0-4,2):
        vals16=[struct.unpack_from("<H",b,off)[0] for _,_,_,b,_ in recs]
        vals16s=[struct.unpack_from("<h",b,off)[0] for _,_,_,b,_ in recs]
        v32=[struct.unpack_from("<i",b,off)[0] for _,_,_,b,_ in recs]
        for nm,v in (("u16",vals16),("i16",vals16s),("i32",v32)):
            # rank with ties allowed: non-decreasing
            nd=all(v[k]<=v[k+1] for k in range(N-1))
            if nd and v[0]<v[-1] and v[0]<=5:
                print("MONO",nm,hex(off),v[:6],v[-3:])
    mem.close()
