import sys, struct, json
sys.path.insert(0,r"<fm27game>/scripts")
from t25_live_broker import connect_fm, FileLock, LOCK_PATH
PID=29412
out={}
with FileLock(LOCK_PATH):
    pid,mod,prof,mem=connect_fm(PID); base=mod.base
    def Q(va):
        b=mem.read_bytes(va,8); return struct.unpack("<Q",b)[0] if b and len(b)==8 else 0
    for label,rva in [("men",0x587B960),("women",0x587B978)]:
        beg=Q(base+rva); end=Q(base+rva+8); cnt=(end-beg)//8
        gidx_set={}; g2f_set={}; recs=[]
        for i in range(cnt):
            t=Q(beg+i*8)
            if not t: continue
            raw=mem.read_bytes(t,0x1c0) or b""
            if len(raw)<0x1c0: continue
            gidx_set[raw[0xb9]]=gidx_set.get(raw[0xb9],0)+1
            g2f_set[raw[0x2f]]=g2f_set.get(raw[0x2f],0)+1
            P=struct.unpack_from("<Q",raw,0x170)[0]
            if not P: continue
            r=Q(P+0x108+8*raw[0xb9])
            if not r or r<0x10000: continue
            b=mem.read_bytes(r,0x880)
            if not b or len(b)<0x880: continue
            pts=struct.unpack_from("<f",b,0x274)[0]
            fl=b[0x87f]
            recs.append((pts,i,fl))
        out[label]={"count":cnt,"gidx":gidx_set,"g2f":g2f_set,
            "nrec":len(recs),
            "flag1":sum(1 for p,i,f in recs if f==1),
            "with_pts":sum(1 for p,i,f in recs if p>0),
            "max":max([p for p,i,f in recs] or [0]),
            "min_pos":min([p for p,i,f in recs if p>0] or [0]),
            "top":[ (round(p,1),i) for p,i,f in sorted(recs,reverse=True)[:5] ]}
    out["base"]=hex(base); out["pid"]=pid
print(json.dumps(out,indent=1,ensure_ascii=False))
