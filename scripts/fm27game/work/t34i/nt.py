import sys, struct
sys.path.insert(0,r"<fm27game>/scripts")
from t25_live_broker import connect_fm, read_u64, FileLock, LOCK_PATH
PID=29412
with FileLock(LOCK_PATH):
    pid,mod,prof,mem=connect_fm(PID); base=mod.base
    def q(rva): 
        b=mem.read_bytes(base+rva,8); return struct.unpack("<Q",b)[0] if b else 0
    def vb(va,n=64):
        b=mem.read_bytes(va,n); return b
    for label,rva in [("men",0x587B960),("women",0x587B978)]:
        beg=q(rva); end=q(rva+8)
        print(label,"beg",hex(beg),"end",hex(end),"count",(end-beg)//8 if beg and end>=beg else None)
        for i in range(min(3,(end-beg)//8 if beg and end>=beg else 0)):
            p=struct.unpack("<Q",vb(beg+i*8,8))[0]
            if p<0x10000: continue
            raw=vb(p,0x1000)
            cont=struct.unpack_from("<Q",raw,0x30)[0]
            b9=None; contb9=None
            if 0x10000<cont<0x7fffffffffff:
                cb=vb(cont,0x1000)
                if cb: contb9=cb[0xb9]
            print("  team",i,hex(p),"vt",hex(struct.unpack_from("<Q",raw,0)[0]-base),"cont",hex(cont),"cont+0xb9",contb9,
                  "f87f",raw[0x87f] if len(raw)>0x880 else None)
    mem.close()
