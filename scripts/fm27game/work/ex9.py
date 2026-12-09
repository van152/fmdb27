import sys,re,collections; sys.path.insert(0,r'<fm27game>/lib')
import live_mem as lm
p=lm.Proc.by_name('fm.exe')
print('pid',p.pid)
regs=p.regions(min_size=0x1000,types=(lm.MEM_PRIVATE,lm.MEM_MAPPED))
pat=re.compile(b'[\x01-\x14]{51,400}')
hits=[]
for r in regs:
    d=p.read(r['base'],r['size']); n=len(d)
    for m in pat.finditer(d):
        s,e=m.start(),m.end()
        if s>0 and 1<=d[s-1]<=20: continue
        if e<n and 1<=d[e]<=20: continue
        w=d[s:e]
        if len(set(w))<10: continue
        hits.append((r['base']+s,len(w)))
print('hits',len(hits))
print(collections.Counter(L for _,L in hits).most_common(10))
hi=[a for a,_ in hits]
hi.sort()
cnt=collections.Counter()
for i in range(len(hi)):
    for j in range(i+1,min(i+80,len(hi))):
        dd=hi[j]-hi[i]
        if 0<dd<=0x8000: cnt[dd]+=1
print('top diffs',cnt.most_common(25))
