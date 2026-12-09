import numpy as np, json, collections
c={k:np.load(f'cls{k}.npy') for k in (1,2,3,4,5)}
def col(a,off,w):
    if w==1: return a[:,off].astype(np.int64)
    return a[:,off:off+w].copy().view(f'<u{w}').ravel().astype(np.int64)
def rep(name,arr,off,w,signed=False):
    if w==1: v=arr[:,off].astype(np.int16 if signed else np.uint8)
    else: v=arr[:,off:off+w].copy().view(f'<i{w}' if signed else f'<u{w}').ravel().astype(np.int64)
    u=np.unique(v)
    print(f'{name:22s} ro={off:>3} w={w} uniq={len(u):>7} min={v.min():>12} max={v.max():>12} zeros={int((v==0).sum()):>7}')
    return v
print('== class2 (476158) full sweep ==')
a=c[2]
for off,w in [(1,1),(2,4),(6,4),(10,4),(14,4),(18,4),(22,4),(26,4),(30,4),(34,4),(38,4),
              (42,2),(44,2),(46,2),(48,2),(50,2),(52,2),(54,2),(56,2),(58,2),
              (60,1),(61,1),(62,1),(63,4),(67,4),(71,4),(75,4),(79,4)]:
    rep(f'ro{off}',a,off,w,signed=(off in (42,44,46,48,50)))
print()
print('== class1 (166064) ==')
a=c[1]
for off,w in [(1,1),(2,4),(6,4),(10,4),(34,4),(38,4),(42,2),(44,2),(46,2),(48,2),(50,2),(52,2),(54,2),(62,1),(63,4),(67,4)]:
    rep(f'ro{off}',a,off,w,signed=(off in (42,44,46,48,50)))
print()
print('== class3 (4757) ==')
a=c[3]
for off,w in [(1,1),(2,4),(6,4),(10,4),(34,4),(38,4),(42,2),(52,2),(62,1)]:
    rep(f'ro{off}',a,off,w,signed=(off in (42,)))
