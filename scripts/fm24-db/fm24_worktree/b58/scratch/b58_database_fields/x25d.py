import sys, struct, collections
sys.path.insert(0,'<work-root>/fm24_worktree/b58/scripts')
sys.path.insert(0,'<work-root>/fm24/tools/python')
import modding_read_dbdat as d
DB=r'<steam-lib>/steamapps/common/Football Manager 2024/data/database/db/2430/2430_fm'
p,dd,ll=d._entries(DB,'client_db.dat')
e=next(x for x in ll['entries'] if x['path'].endswith('table_25.dat'))
raw=d._decompress_entry(dd,ll['data_base'],e)
cnt=struct.unpack_from('<I',raw,8)[0]; S=127
rows=[raw[14+i*S:14+(i+1)*S] for i in range(cnt)]

def hx(r):
    return ' '.join(r[i:i+1].hex() for i in range(len(r)))
for i in (603,604,810,600,262,639,7):
    r=rows[i]
    print('row %4d duni=%d'%(i,struct.unpack_from('<Q',r,118)[0]))
    for k in range(0,S,16):
        print('  %3d: %s'%(k,' '.join('%02x'%b for b in r[k:k+16])))
