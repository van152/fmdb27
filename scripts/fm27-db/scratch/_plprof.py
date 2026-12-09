import sys,time,struct; sys.path.insert(0,'scripts')
import fm27_config as cfg, w2_02_containers as C
import numpy as np
MUID=7458500
t=time.time()
idx=C.zstd_decode(cfg.dat_path('pl_hist_index.dat').read_bytes(),'i')[1]
print('idx decode',round(time.time()-t,2),flush=True)
cnt=struct.unpack_from('<I',idx,0)[0]
pairs=np.frombuffer(idx,dtype='<u4',count=cnt*2,offset=4).reshape(cnt,2)
hit=np.where(pairs[:,0]==MUID)[0]; o=int(pairs[hit[0],1])
sh,idp=C.tadc_split(cfg.dat_path('pl_hist_id.dat').read_bytes(),'id')
t=time.time(); idd=C.decode_seekable(idp)['data']; print('id decode',round(time.time()-t,2),flush=True)
first=struct.unpack_from('<I',idd,o*8)[0]; last=struct.unpack_from('<I',idd,o*8+4)[0]
sh2,dtp=C.tadc_split(cfg.dat_path('pl_hist_dt.dat').read_bytes(),'dt')
t=time.time(); fast=C.parse_seek_table_fast(dtp); print('dt parse_fast',round(time.time()-t,2),flush=True)
t=time.time(); dt=C.decode_seekable(dtp)['data']; print('dt FULL decode',round(time.time()-t,2),flush=True)
target=32826068
t=time.time(); m=C.mutate_seekable_byte(dtp,target+6,99); print('mutate',round(time.time()-t,2),flush=True)
t=time.time(); back=C.decode_seekable(m['payload'])['data']; print('redecode',round(time.time()-t,2),flush=True)
