import sys, struct
sys.path.insert(0, r'<fm27game>/lib')
import live_mem as lm
import numpy as np
p = lm.Proc.by_name('editor.exe')
runs = np.load(r'<fm27game>/work/t22b/runs2.npy')
print('runs', len(runs))
# distribution of lengths
from collections import Counter
print(Counter(int(x) for x in runs[:,1]).most_common())
for addr, L in runs[:6]:
    addr=int(addr); L=int(L)
    d = p.read(addr-64, L+128)
    print('=== run', hex(addr), 'len', L)
    for m in range(0, len(d), 16):
        print(hex(addr-64+m), d[m:m+16].hex(' '), d[m:m+16])
