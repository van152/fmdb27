import numpy as np
p=r'D:/tmp/fm24/archive/people_bins/basic_people_db.uncompressed.bin'
d=open(p,'rb').read()
W=np.load(r'D:/tmp/fm24-wtb36/tmp_b36/basic_walk.npy')
rows=[w for w in W if int(w[3])==7458500]
print('messi recs',rows)
for s,e,o,pid in rows:
    s,e,o,pid=int(s),int(e),int(o),int(pid)
    print(f'start={s} end={e} len={e-s} ord={o} pid={pid}')
    for i in range(0,e-s,16):
        print(f'{i:4d} ' + ' '.join(f'{b:02x}' for b in d[s+i:s+i+16]))
