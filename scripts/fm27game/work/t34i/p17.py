import sys,struct
sys.path.insert(0,r"<fm27game>/scripts")
from t25_live_broker import connect_fm, FileLock, LOCK_PATH
with FileLock(LOCK_PATH):
    pid,mod,prof,mem=connect_fm(29412); base=mod.base
    g=mem.read_bytes(base+0x588AE40,8)
    print("window bytes",g.hex(),"day",struct.unpack_from("<H",g,0)[0],
          "year",struct.unpack_from("<H",g,2)[0],"u32",hex(struct.unpack_from("<I",g,4)[0]))
    print("seed 0x5840A20",struct.unpack("<H",mem.read_bytes(base+0x5840A20,2))[0])
    print("current_date",hex(struct.unpack("<I",mem.read_bytes(base+0x58268E0,4))[0]))
    def Q(va):
        b=mem.read_bytes(va,8); return struct.unpack("<Q",b)[0] if b else 0
    for label,ptr in [("men",0x587B960),("women",0x587B978)]:
        beg=Q(base+ptr); n=(Q(base+ptr+8)-beg)//8
        pts=[];act=0;nonint=0;neg=0;flags={}
        for i in range(n):
            t=Q(beg+i*8); raw=mem.read_bytes(t,0x1c0)
            dt=struct.unpack_from("<Q",raw,0x170)[0]
            gid=raw[0xb9]
            if not dt: continue
            r=Q(dt+gid*8+0x108)
            if not r: continue
            rb=mem.read_bytes(r,0x8A0)
            p=struct.unpack_from("<f",rb,0x274)[0]
            fl=rb[0x87f]; flags[fl]=flags.get(fl,0)+1
            if fl==1: act+=1
            if p!=int(p): nonint+=1
            if p<0: neg+=1
            pts.append((i,p,rb[0xb9]))
        vs=sorted(p for _,p,_ in pts)
        print(label,"n",n,"recs",len(pts),"active",act,"nonint",nonint,"neg",neg,"flags",flags)
        print("  pts min/max",vs[0],vs[-1],"top5",vs[-5:])
        print("  gid set",set(x[2] for x in pts))
    mem.close()
