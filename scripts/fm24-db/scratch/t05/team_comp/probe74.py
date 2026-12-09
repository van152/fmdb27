import numpy as np, struct
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
t21=open('scratch/t05/team_comp/_t21.bin','wb')
# cache table_21
import runpy
h=runpy.run_path(r'<work-root>/fm24/scripts/modding_read_dbdat.py')
DB=r'<steam-lib>/steamapps/common/Football Manager 2024\data\database\db\2430\2430_fm\server_db.dat'
ents=h['list_tables'](DB, archive='server_db.dat')
def load(tid):
    e=h['_resolve_table'](tid,ents,'server_db.dat')
    with open(DB,'rb') as f:
        f.seek(e['offset']); buf=f.read(e['packed_size']+64)
    i=buf.find(bytes.fromhex('28b52ffd'))
    return h['_stream_decompress'](buf[i:], e['size'])
T21=load(21); t21.write(T21); t21.close()
S=181;HDR=14
def u21(i,off): return struct.unpack_from('<I',T21,HDR+i*S+off)[0]
def f21(i,off): return struct.unpack_from('<f',T21,HDR+i*S+off)[0]
def u32(p): return int(bb[p])|int(bb[p+1])<<8|int(bb[p+2])<<16|int(bb[p+3])<<24
AN={'Liverpool':(172800,53.43082,-2.96083),'ManCity':(173568,53.48314,-2.20038),
 'Arsenal':(153856,51.55506,-0.10845),'Chelsea':(161024,51.48164,-0.19095),
 'Bayern':(233728,48.21880,11.62472),'Barcelona':(436992,41.36486,2.15564),
 'PSG':(221952,48.84139,2.25306),'Juventus':(291328,45.11000,7.64110),
 'Dortmund':(231680,51.49260,7.45181),'Ajax':(253696,52.31440,4.94200),
 'Inter':(290304,45.47806,9.12400),'Milan':(281088,45.47806,9.12400),
 'Tottenham':(186112,51.60521,-0.06640),'Newcastle':(175872,54.97548,-1.62164)}
EXP={'Liverpool':67,'ManCity':7716,'Arsenal':7718,'Chelsea':27,'Bayern':12048,'Barcelona':423,
 'PSG':351,'Juventus':567,'Dortmund':642,'Ajax':754,'Inter':563,'Milan':2474,
 'Tottenham':19737,'Newcastle':79}
print('%-12s %5s %5s | +16   expect  | t21(+16) lat/lon      | t21(expect) lat/lon'%('club','row','body'))
ok16=0; okexp=0
for name,(d,la,lo) in AN.items():
    i=b.find(struct.pack('<Q',d)); k=int(np.searchsorted(starts,i,side='right')-1)
    s=int(starts[k]); v=u32(s+16); e=EXP[name]
    a=(round(f21(v,160),4),round(f21(v,164),4)) if v<48413 else None
    c=(round(f21(e,160),4),round(f21(e,164),4))
    hit = a and abs(a[0]-la)<0.02 and abs(a[1]-lo)<0.02
    if hit: ok16+=1
    print('%-12s %5d %5d | %-5d %-7d | %-22s | %-22s %s'%(name,k,int(body[k]),v,e,a,c,'+16-OK' if hit else ''))
print('\n+16 as Tsti validated: %d/14'%ok16)
