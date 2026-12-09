import numpy as np
c={k:np.load(f'cls{k}.npy') for k in (1,2,3,4,5)}
print('=== class1 full field table ===')
a=c[1]
def st(v):
    u=np.unique(v); return f'uniq={len(u):>6} min={v.min():>11} max={v.max():>11} zero={int((v==0).sum()):>6}'
for o,w in ((1,1),(52,2),(54,2),(56,2),(58,2),(60,1),(61,1),(62,1)):
    v=a[:,o:o+w].copy().view(f'<u{w}').ravel().astype(np.int64) if w>1 else a[:,o].astype(np.int64)
    print(f'  ro{o}:u{w:<2} {st(v)}  sample={np.unique(v)[:8].tolist()}')
print()
print('=== the 8B base prefix ro63..70, per-byte, all classes ===')
for k in (1,2,3):
    a=c[k]
    print(f'-- class{k}')
    for b in range(8):
        v=a[:,63+b].astype(np.int64)
        u=np.unique(v)
        print(f'   ro{63+b}: u8 uniq={len(u):>4} values={u[:8].tolist()}')
print()
print('=== 8B prefix as u64: bit census class1 ===')
p=c[1][:,63:71].view('<u8').ravel()
import collections
for bit in range(64):
    n=int(((p>>np.uint64(bit))&np.uint64(1)).sum())
    if n: print(f'   bit{bit}: {n} rows')
