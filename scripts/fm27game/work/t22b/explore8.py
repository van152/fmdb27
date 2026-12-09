import sys, struct
sys.path.insert(0, r'<fm27game>/lib')
import live_mem as lm
import numpy as np
from collections import Counter
p = lm.Proc.by_name('editor.exe')
runs = np.load(r'<fm27game>/work/t22b/runs2.npy')
regs = p.regions(min_size=1)
def region_of(a):
    for r in regs:
        if r['base'] <= a < r['base']+r['size']:
            return r
    return None
for L in (54, 51, 55, 64):
    sub = [int(x) for x in runs[runs[:,1]==L][:,0]]
    print('=== len', L, 'count', len(sub))
    # check modulo stride 968 in each region
    for st in (968, 960, 54, 56):
        c = Counter()
        for a in sub[:2000]:
            r = region_of(a)
            if r: c[(a-r['base']) % st] += 1
        print('  stride',st, c.most_common(4))
