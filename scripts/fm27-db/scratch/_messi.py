import sys,struct; sys.path.insert(0,'scripts')
import fm27_config as cfg, w2_02_containers as C
import numpy as np
idx=C.zstd_decode(cfg.dat_path('pl_hist_index.dat').read_bytes(),'i')[1]
cnt=struct.unpack_from('<I',idx,0)[0]
pairs=np.frombuffer(idx,dtype='<u4',count=cnt*2,offset=4).reshape(cnt,2)
hit=np.where(pairs[:,0]==7458500)[0]
print('index hit',hit,'ordinal',pairs[hit[0],1] if len(hit) else None)
o=int(pairs[hit[0],1])
sh,idp=C.tadc_split(cfg.dat_path('pl_hist_id.dat').read_bytes(),'id')
idd=C.decode_seekable(idp)['data']
first=struct.unpack_from('<I',idd,o*8)[0]; last=struct.unpack_from('<I',idd,o*8+4)[0]
print('first',first,'last',last,'stride44 rows',(last-first)//44+1)
sh2,dtp=C.tadc_split(cfg.dat_path('pl_hist_dt.dat').read_bytes(),'dt')
dt=C.decode_seekable(dtp)['data']
for pos in range(first,last+1,44):
    y0,y1=struct.unpack_from('<H',dt,pos)[0],struct.unpack_from('<H',dt,pos+2)[0]
    print(' row off',pos,'years',y0,y1,'goals',dt[pos+6])
