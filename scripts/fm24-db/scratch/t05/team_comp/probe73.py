import numpy as np, struct, runpy
h=runpy.run_path(r'<work-root>/fm24/scripts/modding_read_dbdat.py')
DB=r'<steam-lib>/steamapps/common/Football Manager 2024\data\database\db\2430\2430_fm\server_db.dat'
ents=h['list_tables'](DB, archive='server_db.dat')
def load(tid):
    e=h['_resolve_table'](tid,ents,'server_db.dat')
    with open(DB,'rb') as f:
        f.seek(e['offset']); buf=f.read(e['packed_size']+64)
    i=buf.find(bytes.fromhex('28b52ffd'))
    return h['_stream_decompress'](buf[i:], e['size'])
t21=load(21)
print('t21 len',len(t21))
cnt21=struct.unpack_from('<I',t21,8)[0]; print('count',cnt21)
S=181; HDR=14
def u32p(p): return struct.unpack_from('<I',t21,p)[0]
def f32(p): return struct.unpack_from('<f',t21,p)[0]
for i in (0,67,7716,12048):
    s=HDR+i*S
    print('row',i,'lat',round(f32(s+160),5),'lon',round(f32(s+164),5),'duni',u32p(s+172),u32p(s+176),'Scpy',u32p(s))
