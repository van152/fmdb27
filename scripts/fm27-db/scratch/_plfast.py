import sys,time,struct; sys.path.insert(0,'scripts')
import fm27_config as cfg, w2_02_containers as C
sh,payload=C.tadc_split(cfg.dat_path('pl_hist_dt.dat').read_bytes(),'dt')
t=time.time(); dec=C.decode_seekable_fast(payload); print('fast decode',round(time.time()-t,2),'frames',len(dec['frames']),'data',len(dec['data']),'cksum',dec['info']['checksum_matches'],flush=True)
target=32826068+6
t=time.time(); m=C.mutate_seekable_byte(payload,target,99); print('mutate',round(time.time()-t,2),'frame',m['frame_index'],flush=True)
t=time.time(); dec2=C.decode_seekable_fast(m['payload']); print('redecode',round(time.time()-t,2),'cksum',dec2['info']['checksum_matches'],flush=True)
diffs=[i for i,(a,b) in enumerate(zip(dec['data'],dec2['data'])) if a!=b]
print('diffs',len(diffs),diffs[:5],'val',dec2['data'][target],flush=True)
