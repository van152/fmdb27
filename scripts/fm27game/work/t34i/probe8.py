import sys, struct
sys.path.insert(0,r"<fm27game>/scripts")
from t25_live_broker import connect_fm, FileLock, LOCK_PATH
PID=29412
with FileLock(LOCK_PATH):
    pid,mod,prof,mem=connect_fm(PID); base=mod.base
    def Q(va):
        b=mem.read_bytes(va,8); return struct.unpack("<Q",b)[0] if b and len(b)==8 else 0
    out={}
    for label,rva in [("men",0x587B960),("women",0x587B978)]:
        beg=Q(base+rva); end=Q(base+rva+8); cnt=(end-beg)//8
        recs=[]
        for i in range(cnt):
            t=Q(beg+i*8)
            if not t: continue
            raw=mem.read_bytes(t,0x1c0) or b""
            if len(raw)<0x1c0: continue
            g=raw[0x2f]; gid=raw[0xb9]
            arrp=struct.unpack_from("<Q",raw,0x170)[0]
            if not arrp: continue
            r=Q(arrp+8*(33+gid))
            if not r: continue
            recs.append((i,r,gid))
        print("==",label,len(recs),"sample",[(i,hex(r)) for i,r,_ in recs[:3]])
        data=[]
        for i,r,gid in recs:
            buf=mem.read_bytes(r,0x8a0) or b""
            if len(buf)<0x8a0: continue
            pts=struct.unpack_from("<f",buf,0x274)[0]
            data.append((pts,i,r,buf))
        data.sort(key=lambda x:-x[0])
        print("  top:",[("%.0f"%p,i) for p,i,_,_ in data[:6]])
        print("  btms:",[("%.0f"%p,i) for p,i,_,_ in data[-3:]])
        out[label]=data
    # find int16/int32 fields monotone with rank ordering
    data=out["women"]
    import collections
    cand={}
    for off in range(0x600,0x8a0,2):
        vals=[]
        ok=True
        for k,(p,i,r,buf) in enumerate(data):
            v=struct.unpack_from("<h",buf,off)[0]
            vals.append(v)
        s=sorted(vals)
        if vals==list(range(1,len(data)+1)):
            print("pos-int16 exact ascending at 0x%x"%off)
            cand[off]=vals
    print("candidates",[hex(k) for k in cand])
    mem.close()
