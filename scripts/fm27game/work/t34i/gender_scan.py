import sys,struct,re,collections
sys.path.insert(0,r"<fm27game>/scripts")
from t25_re_toolkit import PluginToolkit
tk=PluginToolkit()
mm=tk.mm
# find text section
text=[s for s in tk.secs if s["chars"]&0x20000000][0]
start,end=text["rp"],text["rp"]+text["rsz"]
def scan(pat,label,limit=100000):
    res=[]
    i=start
    n=0
    while True:
        i=mm.find(pat,i,end)
        if i<0: break
        res.append(i); i+=1; n+=1
        if n>=limit: break
    return res
# pattern: movzx r32, byte ptr [reg + 0xf8]  -> 0F B6 <modrm> F8
res=[]
i=start
while True:
    i=mm.find(b"\x0f\xb6",i,end)
    if i<0: break
    modrm=mm[i+2]; disp=mm[i+3]
    mod=(modrm>>6)&3; rm=modrm&7
    if mod in (1,2) and disp in (0xf8,0xb9,0x2f):
        res.append((i,disp))
    i+=1
funcs=collections.Counter()
for off,disp in res:
    rva=tk.off2rva(off)
    f=tk.find_func(rva)
    if f: funcs[(f[0],disp)]+=1
agg=collections.defaultdict(list)
for (fr,disp),c in funcs.items():
    agg[fr].append((disp,c))
print("total sites",len(res),"funcs",len(agg))
for fr,lst in sorted(agg.items(), key=lambda kv:-sum(c for _,c in kv[1]))[:40]:
    print(hex(fr), sum(c for _,c in lst), sorted((hex(d),c) for d,c in lst))
tk.close()
