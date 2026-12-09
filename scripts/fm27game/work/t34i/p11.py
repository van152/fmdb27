import sys, struct
sys.path.insert(0,r"<fm27game>/scripts")
from t25_live_broker import connect_fm, FileLock, LOCK_PATH
with FileLock(LOCK_PATH):
    pid,mod,prof,mem=connect_fm(29412); base=mod.base
    def Q(va):
        b=mem.read_bytes(va,8); return struct.unpack("<Q",b)[0] if b and len(b)==8 else 0
    for label,rva in [("men",0x587B960),("women",0x587B978)]:
        beg=Q(base+rva); cnt=(Q(base+rva+8)-beg)//8
        nz=0; nz2=0; vt=set()
        for i in range(cnt):
            t=Q(beg+i*8); raw=mem.read_bytes(t,0x40) or b""
            if len(raw)<0x40: continue
            if struct.unpack_from("<Q",raw,0x30)[0]: nz+=1
            if struct.unpack_from("<Q",raw,0x28)[0]: nz2+=1
            vt.add(struct.unpack_from("<Q",raw,0)[0]-base)
        print(label,"count",cnt,"+0x30 nonzero",nz,"+0x28 nonzero",nz2,"vts",[hex(x) for x in vt])
    mem.close()
