import sys,re,collections; sys.path.insert(0,r'<fm27game>/lib')
import live_mem as lm
p=lm.Proc.by_name('fm.exe')
regs=p.regions(min_size=0x1000,types=(lm.MEM_PRIVATE,lm.MEM_MAPPED))
pat=re.compile(b'[\x00-\x14]{51,}')
runs=[]
for r in regs:
    d=p.read(r['base'],r['size'])
    for m in pat.finditer(d):
        L=m.end()-m.start()
        if 51<=L<=62:
            runs.append((r['base']+m.start(),L))
print('runs 51..62:',len(runs))
print(collections.Counter(L for _,L in runs).most_common())
bylen=collections.defaultdict(list)
for a,L in runs: bylen[L].append(a)
for L in (51,52,53):
    v=sorted(bylen[L]); cnt=collections.Counter()
    for i in range(1,len(v)):
        dd=v[i]-v[i-1]
        if 0<dd<=0x4000: cnt[dd]+=1
    print('len',L,'n',len(v),'top strides',cnt.most_common(12))
