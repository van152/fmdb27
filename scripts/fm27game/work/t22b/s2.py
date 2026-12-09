import sys, struct
sys.path.insert(0, r'<fm27game>/lib')
import live_mem as lm
p = lm.Proc.by_name('editor.exe')

for a in (0x8d5b2700, 0x8d5b89c0, 0x8d5cf0d0):
    print('==== name at', hex(a))
    d = p.read(a - 0x40, 0x100)
    for i in range(0, len(d), 16):
        print(hex(a - 0x40 + i), d[i:i+16].hex(' '), d[i:i+16])
