import sys, struct
sys.path.insert(0, r'<fm27game>/lib')
import live_mem as lm
import numpy as np
p = lm.Proc.by_name('editor.exe')
h = np.load(r'<fm27game>/work/t22b/runs.npy')
addrs = h[:,0]; lens=h[:,1]
s = np.sort(addrs)
d = np.diff(s)
idx = np.where(d==968)[0]
print('pairs', len(idx))
# print some groups of 4 consecutive
for k in idx[:3]:
    a = int(s[k])
    print('=== record near', hex(a))
    for j in range(-4, 6):
        print(' ', hex(a+968*j), 'len0x%x'%lens[np.searchsorted(addrs, a+968*j)] if False else '')
    data = p.read(a-64, 968+128)
    for i in range(0, len(data), 16):
        print(hex(a-64+i), data[i:i+16].hex(' '), data[i:i+16])
    break
