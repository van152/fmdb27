import sys,re,collections; sys.path.insert(0,r'<fm27game>/lib')
import live_mem as lm
p=lm.Proc.by_name('fm.exe')
regs=p.regions(min_size=0x1000,types=(lm.MEM_PRIVATE,lm.MEM_MAPPED))
hs=p.scan_int(701095,4,regions=regs,limit=5000)
print('uid hits',len(hs),[hex(h) for h in hs])
for h in hs[:6]:
    print(hex(h)); print(p.read(h-48,112).hex(' '))
