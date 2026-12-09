import sys,re,collections; sys.path.insert(0,r'<fm27game>/lib')
import live_mem as lm
p=lm.Proc.by_name('fm.exe')
print('pid',p.pid)
regs=p.regions(min_size=0x1000,types=(lm.MEM_PRIVATE,lm.MEM_MAPPED))
a=0xc749d62901
r=[x for x in regs if x['base']<=a<x['base']+x['size']]
print('region',[(hex(x['base']),hex(x['size']),hex(x['protect'])) for x in r])
# scan length-prefixed ascii names in that region
r=r[0]
d=p.read(r['base'],r['size'])
pat=re.compile(rb'([\x03-\x1e])\x00\x00\x00([A-Za-z\x80-\xff\'\-\. ]{3,30})')
ent=[]
for m in pat.finditer(d):
    L=m.group(1)[0]; s=m.group(2)
    if len(s)<L: continue
    ent.append((r['base']+m.start(), L, s[:L].decode('latin-1')))
print('entries',len(ent))
for i,(ad,L,s) in enumerate(ent[:25]):
    print(hex(ad),L,repr(s), 'diff' , (ad-ent[i-1][0] if i else 0))
diffs=collections.Counter(ent[i][0]-ent[i-1][0] for i in range(1,len(ent)) if 0<ent[i][0]-ent[i-1][0]<0x2000)
print('top diffs',diffs.most_common(15))
