import numpy as np
p=r'D:/tmp/fm24/archive/people_bins/basic_people_db.uncompressed.bin'
d=open(p,'rb').read()
W=np.load(r'D:/tmp/fm24-wtb36/tmp_b36/basic_walk.npy')
def rec(pid):
    return [w for w in W if int(w[3])==pid]
def show(s,e):
    print(f'len={e-s}')
    for i in range(0,e-s):
        print(f'{i:3d}:{d[s+i]:02x}', end='  ')
        if i%8==7: print()
    print()
for label,pid in [('Messi',7458500),('Busquets',1510566),('Alba',67052513),('CR7',735216),('rec1',4),('rec3',12)]:
    r=rec(pid)
    if not r: print(label,'none'); continue
    s,e,o,pid2=int(r[0][0]),int(r[0][1]),int(r[0][2]),int(r[0][3])
    print(f'===== {label} pid={pid} off={s} len={e-s} ord={o}')
    show(s,e)
