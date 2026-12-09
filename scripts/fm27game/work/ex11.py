import sys; sys.path.insert(0,r'<fm27game>/lib')
import live_mem as lm
p=lm.Proc.by_name('fm.exe')
a=0xc749d62901
d=p.read(a-0x200,0x500)
for i in range(0,len(d),16):
    print(f'{a-0x200+i:012x}  {d[i:i+16].hex(" ")}  {"".join(chr(c) if 32<=c<127 else "." for c in d[i:i+16])}')
