"""Full-row validation: +131/+133 as weight/height across all long rows; distribution sanity."""
import numpy as np, pickle, collections
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
# For long rows (>600) with the '53 ff 00 00 01' marker at rel126
marker=b'\x53\xff\x00\x00\x01'
mm=0; tot=0; hvals=collections.Counter(); wvals=collections.Counter()
for s,e,o,pid,nm in rows:
    if e-s<600: continue
    tot+=1
    if d[s+126:s+131]==marker:
        mm+=1
        w=int.from_bytes(d[s+131:s+133],'little'); h=int.from_bytes(d[s+133:s+135],'little')
        hvals[h]+=1; wvals[w]+=1
print('long rows',tot,'marker present',mm, f'{mm/tot:.3f}')
def pct(c):
    ks=sorted(c); 
    import itertools
    cum=0; out={}
    n=sum(c.values())
    for k in ks:
        cum+=c[k]
        out[k]=cum/n
    def q(p):
        for k in ks:
            if out[k]>=p: return k
    return q
qh=pct(hvals); qw=pct(wvals)
print('height q1/q50/q99', qh(0.01), qh(0.5), qh(0.99), 'n',len(hvals))
print('weight q1/q50/q99', qw(0.01), qw(0.5), qw(0.99), 'n',len(wvals))
print('height range', min(hvals), max(hvals))
print('weight range', min(wvals), max(wvals))
print('most common heights', hvals.most_common(12))
print('most common weights', wvals.most_common(12))
