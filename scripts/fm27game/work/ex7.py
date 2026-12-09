import sys; sys.path.insert(0,r'<fm27game>/lib')
import live_mem as lm
p=lm.Proc.by_name('fm.exe')
regs=p.regions(min_size=0x1000,types=(lm.MEM_PRIVATE,lm.MEM_MAPPED))
def reg(a):
    for x in regs:
        if x['base']<=a<x['base']+x['size']: return x
for a in (0x8248a57cd5,0x82507a93b0,0x81bb1151b0,0x82504b9f20,0x82503fbc20):
    r=reg(a)
    print(hex(a), r and (hex(r['base']),hex(r['size']),hex(r['protect'])), 'readlen',len(p.read(a,16)))
