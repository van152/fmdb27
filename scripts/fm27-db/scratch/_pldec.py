import sys,time,struct; sys.path.insert(0,'scripts')
import fm27_config as cfg, w2_02_containers as C
import zstandard
sh,payload=C.tadc_split(cfg.dat_path('pl_hist_dt.dat').read_bytes(),'dt')
fast=C.parse_seek_table_fast(payload)
frames=fast['frames']
print('frames',len(frames),flush=True)
t=time.time()
d=zstandard.ZstdDecompressor()
out=bytearray()
for f in frames:
    out.extend(C.decompress_region(f)[0])
print('decompress all',round(time.time()-t,2),flush=True)
t=time.time()
n=0
for f in frames[:2000]:
    C.zstd_frame_checksum(C.decompress_region(f)[0]); n+=1
print('checksum 2000 frames',round(time.time()-t,2),'rate',round(n/(time.time()-t),1),flush=True)
