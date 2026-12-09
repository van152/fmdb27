import sys,re,collections; sys.path.insert(0,r'<fm27game>/lib')
import live_mem as lm
p=lm.Proc.by_name('fm.exe')
regs=p.regions(min_size=0x1000,types=(lm.MEM_PRIVATE,lm.MEM_MAPPED))
pat=re.compile(b'[\x01-\x14]{51,}')
runs=[]
for r in regs:
    d=p.read(r['base'],r['size']); n=len(d)
    for m in pat.finditer(d):
        s,e=m.start(),m.end()
        if s>0 and 1<=d[s-1]<=20: continue
        if e<n and 1<=d[e]<=20: continue
        runs.append((r['base']+s,e-s))
print('maximal runs >=51:',len(runs))
print(collections.Counter(min(L,80) for _,L in runs).most_common(20))
ex=[(a,L) for a,L in runs if L==51]
print('exactly 51:',len(ex))
for a,L in ex[:10]:
    print(hex(a),L,p.read(a-0x20,51+0x40).hex(' '))
