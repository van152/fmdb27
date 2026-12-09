import sys,time; sys.path.insert(0,r'<fm27game>/lib')
import live_mem as lm
for i in range(5):
    p=lm.Proc.by_name('fm.exe')
    regs=p.regions(min_size=0x1000,types=(lm.MEM_PRIVATE,))
    print(p.pid,'private regs',len(regs),'MB',round(sum(r['size'] for r in regs)/1e6),'haaland',[hex(x) for x in p.scan_ascii('Haaland',regions=regs,limit=6)])
    p.close(); time.sleep(2)
