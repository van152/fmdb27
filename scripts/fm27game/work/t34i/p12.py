import sys, struct
sys.path.insert(0,r"<fm27game>/scripts")
from t25_live_broker import connect_fm, FileLock, LOCK_PATH
with FileLock(LOCK_PATH):
    pid,mod,prof,mem=connect_fm(29412); base=mod.base
    def Q(va):
        b=mem.read_bytes(va,8); return struct.unpack("<Q",b)[0] if b and len(b)==8 else 0
    for label,rva in [("men",0x587B960),("women",0x587B978)]:
        beg=Q(base+rva); cnt=(Q(base+rva+8)-beg)//8
        recs=[]
        for i in range(cnt):
            t=Q(beg+i*8); raw=mem.read_bytes(t,0x1c0) or b""
            if len(raw)<0x1c0: continue
            P=struct.unpack_from("<Q",raw,0x170)[0]
            if not P: continue
            r=Q(P+0x108+8*raw[0xb9])
            if not r: continue
            b=mem.read_bytes(r,0x8a0)
            if not b: continue
            recs.append((struct.unpack_from("<f",b,0x274)[0], i, b))
        recs=[x for x in recs if x[0]>0]
        recs.sort(key=lambda x:-x[0])
        N=len(recs); print("==",label,N)
        hits=[]
        for off in range(0,0x8a0-4):
            v=[struct.unpack_from("<H",b,off)[0] for _,_,b in recs]
            if v==list(range(1,N+1)): hits.append(("u16",off))
            v2=[struct.unpack_from("<I",b,off)[0] for _,_,b in recs]
            if v2==list(range(1,N+1)): hits.append(("u32",off))
        print("  exact rank hits:",[(t,hex(o)) for t,o in hits])
    mem.close()
