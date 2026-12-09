import sys, struct
sys.path.insert(0, r'<fm27game>/lib')
import live_mem as lm
import numpy as np

p = lm.Proc.by_name('editor.exe')
runs = np.load(r'<fm27game>/work/t22b/runs2.npy')
run_addr = np.sort(runs[:, 0].astype(np.int64))
run_len = {int(a): int(l) for a, l in runs}

regs = p.regions(min_size=0x1000)
hits = []
for r in regs:
    base, size = r['base'], r['size']
    off = 0
    while off < size:
        n = min(0x1000000, size - off)
        d = p.read(base + off, n)
        m = len(d) // 8 * 8
        if m < 8:
            break
        q = np.frombuffer(d[:m], dtype=np.uint64).astype(np.int64)
        idx = np.searchsorted(run_addr, q)
        idx_c = np.clip(idx, 0, len(run_addr) - 1)
        ok = (run_addr[idx_c] == q)
        if ok.any():
            for i in np.where(ok)[0]:
                hits.append((base + off + int(i) * 8, int(q[i])))
        off += n

print('pointers to attr-runs:', len(hits))
for a, t in hits[:40]:
    print(hex(a), '->', hex(t), 'len', run_len.get(t))
np.save(r'<fm27game>/work/t22b/ptr_hits.npy', np.array(hits, dtype=np.int64))
