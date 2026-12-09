import sys, struct
sys.path.insert(0,r"<fm27game>/scripts")
from t25_live_broker import connect_fm, FileLock, LOCK_PATH
with FileLock(LOCK_PATH):
    pid,mod,prof,mem=connect_fm(29412); base=mod.base
    def Q(va):
        b=mem.read_bytes(va,8); return struct.unpack("<Q",b)[0] if b and len(b)==8 else 0
    print("globals 588AE40/42/44:", mem.read_bytes(base+0x588AE40,8).hex())
#
    print("date:", hex(struct.unpack("<I",mem.read_bytes(base+0x58268E0,4))[0]))
    for label,rva,gid in [("men",0x587B960,0),("women",0x587B978,1)]:
        beg=Q(base+rva); cnt=(Q(base+rva+8)-beg)//8
        st={"n":0,"r0_is_cont":0,"vt_r0":{},"arr":set(),"same_arr":0,"ok_pts":0}
        for i in range(cnt):
            t=Q(beg+i*8); raw=mem.read_bytes(t,0x1c0) or b""
            if len(raw)<0x1c0: continue
            P=struct.unpack_from("<Q",raw,0x170)[0]
            if not P: continue
            st["n"]+=1
            r0=Q(P+0x108+8*gid); st["arr"].add(P)
            if r0==t: st["r0_is_cont"]+=1
            vt=Q(r0) if r0 else 0
            vtr = vt-base if vt>base else vt
            st["vt_r0"][hex(vtr)]=st["vt_r0"].get(hex(vtr),0)+1
            pt=mem.read_bytes(r0+0x274,4) if r0 else b""
            if pt and len(pt)==4:
                v=struct.unpack("<f",pt)[0]
                if v>=0 and v<5000: st["ok_pts"]+=1
        print(label,"n",st["n"],"r0==cont",st["r0_is_cont"],"narr",len(st["arr"]),"vt",st["vt_r0"],"ok_pts",st["ok_pts"])
    mem.close()
