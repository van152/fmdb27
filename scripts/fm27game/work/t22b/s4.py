import sys, struct
sys.path.insert(0, r'<fm27game>/lib')
import live_mem as lm
p = lm.Proc.by_name('editor.exe')
base = 0x5dd5b000
d = p.read(base, 0x1000)
for i in range(0, len(d), 16):
    print(hex(base + i), d[i:i+16].hex(' '), d[i:i+16])
