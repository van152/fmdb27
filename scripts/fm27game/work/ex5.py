import sys,re,collections; sys.path.insert(0,r'<fm27game>/lib')
import live_mem as lm
p=lm.Proc.by_name('fm.exe')
regs=p.regions(min_size=0x1000,types=(lm.MEM_PRIVATE,lm.MEM_MAPPED))
print('regs',len(regs),'MB',sum(r['size'] for r in regs)/1e6)
for s in ('Premier League','Arsenal','Manchester City','Błaszczykowski'.encode('utf-8')[2:].decode('latin-1'),'Erling Braut Haaland','Jakub'):
    try:
        hs=p.scan_ascii(s,regions=regs,limit=8)
        print(repr(s),len(hs),[hex(h) for h in hs[:5]])
    except Exception as e: print(s,'err',e)
print('window title?')
