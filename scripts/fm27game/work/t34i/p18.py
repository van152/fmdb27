import sys,struct
sys.path.insert(0,r"<fm27game>/scripts")
from t25_live_broker import connect_fm, FileLock, LOCK_PATH
def u64(b,o): return struct.unpack_from("<Q",b,o)[0]
with FileLock(LOCK_PATH):
    pid,mod,prof,mem=connect_fm(29412); base=mod.base
    def Q(va):
        b=mem.read_bytes(va,8); return struct.unpack("<Q",b)[0] if b else 0
    for label,ptr in [("men",0x587B960),("women",0x587B978)]:
        beg=Q(base+ptr); n=(Q(base+ptr+8)-beg)//8
        print("==",label,n)
        for i in range(min(n,3)):
            t=Q(beg+i*8); raw=mem.read_bytes(t,0x1c0)
            obj=u64(raw,0x30)
            print(" team",i,hex(t),"| +0x2f",raw[0x2f],"| obj",hex(obj))
            if not obj: continue
            ob=mem.read_bytes(obj,0x1c0)
            if not ob: continue
            print("   obj +0x2f",ob[0x2f],"+0xb9",ob[0xb9],"+0xd8",hex(u64(ob,0xd8)),"+0x170",hex(u64(ob,0x170)))
            for tn,off in [("d8",0xd8),("170",0x170)]:
                P=u64(ob,off)
                if not P: continue
                pv=mem.read_bytes(P,0x130)
                if not pv: continue
                for gid in (0,1):
                    r=u64(pv,0x108+gid*8)
                    if not r: print("   ",tn,"gid",gid,"null"); continue
                    rb=mem.read_bytes(r,0x8a0)
                    if not rb: print("   ",tn,"gid",gid,hex(r),"unreadable"); continue
                    print("   ",tn,"gid",gid,"rec",hex(r),"pts",struct.unpack_from("<f",rb,0x274)[0],
                          "f87f",rb[0x87f],"b9",rb[0xb9],"2f",rb[0x2f])
    mem.close()
