import numpy as np
from collections import Counter
h = np.load(r'<fm27game>/work/t22b/runs2.npy')
a = np.sort(h[:,0])
cnt = Counter()
for i in range(len(a)):
    for j in range(i+1, min(i+30, len(a))):
        st = int(a[j]-a[i])
        if 200 <= st <= 4000:
            cnt[st]+=1
for st,c in cnt.most_common(30):
    print(hex(st), st, c)
