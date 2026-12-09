import sys, struct
sys.path.insert(0, r'<fm27game>/lib')
import live_mem as lm
import numpy as np

p = lm.Proc.by_name('editor.exe')
regs = [r for r in p.regions(min_size=0x10000, types=(lm.MEM_PRIVATE,))]

hits = []
for r in regs:
    base, size = r['base'], r['size']
    off = 0
    while off < size:
        n = min(0x800000, size - off)
        d = p.read(base + off, n)
        if len(d) < 64:
            break
        a = np.frombuffer(d[:len(d)//4*4], dtype=np.uint8)
        # candidate: 51..64 consecutive bytes <=20
        le20 = (a <= 20).astype(np.int8)
        # find runs
        # use diff-based run detection
        pad = np.concatenate(([0], le20, [0]))
        dif = np.diff(pad)
        starts = np.where(dif == 1)[0]
        ends = np.where(dif == -1)[0]
        for s, e in zip(starts, ends):
            L = e - s
            if 51 <= L <= 72:
                addr = base + off + int(s)
                hits.append((addr, L))
        off += n

print('raw runs', len(hits))
# group by stride
from collections import Counter
addrs = sorted(h[0] for h in hits)
cnt = Counter()
for i in range(len(addrs)):
    for j in range(i+1, min(i+40, len(addrs))):
        st = addrs[j]-addrs[i]
        if 100 <= st <= 4000:
            cnt[st] += 1
for st, c in cnt.most_common(25):
    print('stride', st, hex(st), c)
np.save(r'<fm27game>/work/t22b/runs.npy', np.array(hits, dtype=np.int64))
print('saved', len(hits))
