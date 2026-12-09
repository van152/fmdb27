import sys, struct
sys.path.insert(0, r'<fm27game>/lib')
import live_mem as lm
import numpy as np

p = lm.Proc.by_name('editor.exe')
regs = [r for r in p.regions(min_size=0x10000)]

hits = []
for r in regs:
    base, size = r['base'], r['size']
    off = 0
    while off < size:
        n = min(0x1000000, size - off)
        d = p.read(base + off, n)
        if len(d) < 128:
            break
        a = np.frombuffer(d, dtype=np.uint8)
        ok = ((a >= 1) & (a <= 20)).astype(np.int8)
        pad = np.concatenate(([0], ok, [0]))
        dif = np.diff(pad)
        starts = np.where(dif == 1)[0]
        ends = np.where(dif == -1)[0]
        for s, e in zip(starts, ends):
            L = int(e - s)
            if 48 <= L <= 80:
                hits.append((base + off + int(s), L))
        off += n

print('candidate runs (all bytes 1..20):', len(hits))
addrs = np.array(sorted(h[0] for h in hits))
print('first', [hex(x) for x in addrs[:20]])
np.save(r'<fm27game>/work/t22b/runs2.npy', np.array(hits, dtype=np.int64))
