import os,sys,time,json
sys.path.insert(0,r'<fm27game>/lib')
import live_mem as lm
OUT=r'<fm27game>/runtime/dump_t23c'
LOG=r'<fm27game>/logs/t23c_watch.log'
def log(m):
    line=time.strftime('%H:%M:%S')+' '+m
    print(line,flush=True)
    open(LOG,'a',encoding='utf-8').write(line+'\n')
log('watch start')
while True:
    try:
        p=lm.Proc.by_name('fm.exe')
    except LookupError:
        time.sleep(1.0); continue
    log(f'fm.exe pid={p.pid} appeared')
    try:
        # wait until db loaded (Haaland present) up to 600s
        t0=time.time(); ok=False
        while time.time()-t0<600:
            regs=p.regions(min_size=0x1000,types=(lm.MEM_PRIVATE,lm.MEM_MAPPED))
            tot=sum(r['size'] for r in regs)
            if tot>2.5e9:
                hs=p.scan_ascii('Haaland',regions=regs,limit=4)
                if len(hs)>=3: ok=True; break
            time.sleep(3)
        log(f'db ready={ok} regions={len(regs)} MB={tot/1e6:.0f}')
        p.dump_to(OUT,types=(lm.MEM_PRIVATE,lm.MEM_MAPPED),log=log)
        log('DUMP DONE')
    except Exception as e:
        log(f'err {e}')
    p.close()
    # avoid re-dumping same pid
    time.sleep(5)
