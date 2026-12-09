import sys,struct; sys.path.insert(0,r'<fm27game>/lib')
import live_mem as lm
p=lm.Proc.by_name('fm.exe')
hit=0x205dfd37bc0
# find row
for i in range(-40,40):
    r=hit+i*16
    k,f,q=struct.unpack('<IIQ',p.read(r,16))
    if k==701095: print('row',hex(r),f,hex(q))
obj=None
for i in range(-40,40):
    r=hit+i*16
    k,f,q=struct.unpack('<IIQ',p.read(r,16))
    if k==701095: obj=q
print('obj',hex(obj))
print(p.read(obj-0x40,0x200).hex(' '))
