import numpy as np, collections
d=open(r'D:/tmp/fm24/archive/people_bins/basic_people_db.uncompressed.bin','rb').read()
W=np.load(r'D:/tmp/fm24-wtb36/tmp_b36/basic_walk.npy')
S=W[(W[:,1]-W[:,0]==83)][:,0].astype(np.int64)
D=np.frombuffer(d,dtype=np.uint8)
A=D[S[:,None]+np.arange(83)[None,:]].astype(np.int32)
cols={c:(A[:,c]|(A[:,c+1]<<8)) for c in (42,44,46,48,50)}
for c,v in cols.items():
    print(f'col{c}: min={v.min()} p5={np.percentile(v,5):.0f} med={np.median(v):.0f} p95={np.percentile(v,95):.0f} max={v.max()} frac<=20={(v<=20).mean():.3f} frac>200={(v>200).mean():.3f}')
print()
# CA<=PA test for each ordered pair
for a in (42,44,46,48,50):
    for b in (42,44,46,48,50):
        if a==b: continue
        ok=(cols[a]<=cols[b]).mean()
        if ok>0.90: print(f'{a}<={b}: {ok:.4f}')
print()
for a in (42,44,46,48,50):
    for b in (42,44,46,48,50):
        if a<b: print(f'  pair {a},{b}: equal={(cols[a]==cols[b]).mean():.3f} a<=b={(cols[a]<=cols[b]).mean():.3f}')
