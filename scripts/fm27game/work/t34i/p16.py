import sys, struct
sys.path.insert(0,r"<fm27game>/scripts")
from t25_live_broker import connect_fm, FileLock, LOCK_PATH
with FileLock(LOCK_PATH):
    pid,mod,prof,mem=connect_fm(29412); base=mod.base
    def Q(va):
        b=mem.read_bytes(va,8); return struct.unpack("<Q",b)[0] if b and len(b)==8 else 0
    men_beg=Q(base+0x587B960); men_n=(Q(base+0x587B968)-men_beg)//8
    wom_beg=Q(base+0x587B978); wom_n=(Q(base+0x587B980)-wom_beg)//8
    men=[Q(men_beg+i*8) for i in range(men_n)]
    wom=[Q(wom_beg+i*8) for i in range(wom_n)]
    wset={a:i for i,a in enumerate(wom)}
    mset={a:i for i,a in enumerate(men)}
    ok=0; bad=0; pairs=[]
    for i,m in enumerate(men):
        raw=mem.read_bytes(m,0x1c0)
        if not raw: continue
        P=struct.unpack_from("<Q",raw,0x170)[0]
        if not P: bad+=1; continue
        other=Q(P+0x110)
        if other in wset:
            ok+=1; pairs.append((i,wset[other]))
        else: bad+=1
    print("men->women link ok",ok,"bad",bad,"of",men_n)
    ok2=0
    for i,w in enumerate(wom):
        raw=mem.read_bytes(w,0x1c0)
        P=struct.unpack_from("<Q",raw,0x170)[0]
        other=Q(P+0x108)
        if other in mset: ok2+=1
    print("women->men link ok",ok2,"of",wom_n)
    print("first pairs",pairs[:8])
    import collections
    d=[b-a for a,b in pairs]
    print("index delta counter",collections.Counter(d).most_common(5))
    mem.close()
