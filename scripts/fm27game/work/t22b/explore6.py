import sys, struct
sys.path.insert(0, r'<fm27game>/lib')
import live_mem as lm
p = lm.Proc.by_name('editor.exe')
h = lm.Proc
runs = __import__('numpy').load(r'<fm27game>/work/t22b/runs2.npy')
a = sorted(int(x) for x in runs[:,0])
i = 0
shown = 0
while i < len(a) and shown < 3:
    # find cluster of >=4 with stride 320
    j = i
    while j+1 < len(a) and a[j+1]-a[j] == 320: j += 1
    if j-i >= 3:
        print('cluster at', hex(a[i]), 'count', j-i+1)
        base = a[i]
        for k in range(-2, 3):
            addr = base + 320*k
            d = p.read(addr-96, 320)
            print('--- rec', hex(addr))
            for m in range(0, len(d), 16):
                print(hex(addr-96+m), d[m:m+16].hex(' '), d[m:m+16])
        shown += 1
        i = j+1
    else:
        i += 1
