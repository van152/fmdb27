import sys, struct, bisect
sys.path.insert(0, 'scripts')
from t25_re_toolkit import PluginToolkit
tk = PluginToolkit(); tk._load_pdata()

def scan(disps):
    cand=set()
    for s in tk.secs:
        if not (s["chars"] & 0x20000000) or s["rsz"]==0: continue
        buf=tk.mm[s["rp"]:s["rp"]+s["rsz"]]; base=s["va"]; n=len(buf)
        for i in range(n-6):
            b0=buf[i]; mi=None
            if b0==0x0F and buf[i+1] in (0xB6,0xBE,0xB7): mi=i+2
            elif b0==0x0F and buf[i+1]==0xB7: mi=i+2
            elif b0 in (0x8A,0x38,0x3A,0x88,0x80,0x8B,0x89,0x8D,0x0F): 
                if b0==0x0F: continue
                mi=i+1
            if mi is None: continue
            m=buf[mi]; mod=m>>6; rm=m&7
            if rm==4 or mod==0: continue
            d = struct.unpack_from('<b',buf,mi+1)[0] if mod==1 else struct.unpack_from('<i',buf,mi+1)[0]
            if d in disps:
                idx=bisect.bisect_right(tk._pdata_beg, base+i)-1
                if idx>=0 and tk._pdata_beg[idx]<=base+i<tk._pdata_end[idx]:
                    cand.add((tk._pdata_beg[idx], base+i, d))
    return cand

A = scan({0x60,0x68})
funcsA = {}
for beg, site, d in A:
    funcsA.setdefault(beg,set()).add(d)
B = scan({0x30,0x3F})
funcsB = {}
for beg, site, d in B:
    funcsB.setdefault(beg,set()).add(d)
inter = set(funcsA) & set(funcsB)
print('A',len(funcsA),'B',len(funcsB),'inter',len(inter))
rows=[]
for f in inter:
    fn=tk.find_func(f); size=fn[1]-fn[0]
    rows.append((size,f,sorted(hex(x) for x in funcsA[f]),sorted(hex(x) for x in funcsB[f])))
rows.sort()
for size,f,a,b in rows[:40]:
    print(hex(f), hex(size), a, b)
tk.close()
