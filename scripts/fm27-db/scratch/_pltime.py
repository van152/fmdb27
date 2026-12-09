import sys,time,struct; sys.path.insert(0,'scripts')
import fm27_config as cfg, w2_02_containers as C
t=time.time()
sh,payload=C.tadc_split(cfg.dat_path('pl_hist_dt.dat').read_bytes(),'dt')
print('split',round(time.time()-t,2),len(payload),flush=True)
t=time.time(); fast=C.parse_seek_table_fast(payload); print('parse_fast',round(time.time()-t,2),'frames',len(fast['frames']),'skip',fast['skip_pos'],flush=True)
t=time.time(); m=C.mutate_seekable_byte(payload,32826068+6,99); print('mutate',round(time.time()-t,2),'frame',m['frame_index'],'total',m['frames_total'],flush=True)
