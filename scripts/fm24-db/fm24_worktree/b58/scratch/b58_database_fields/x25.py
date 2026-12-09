import sys, struct, collections, json
sys.path.insert(0,'<work-root>/fm24_worktree/b58/scripts')
sys.path.insert(0,'<work-root>/fm24/tools/python')
import modding_read_dbdat as d
DB=r'<steam-lib>/steamapps/common/Football Manager 2024/data/database/db/2430/2430_fm'
path,data,layout=d._entries(DB,'client_db.dat')
def raw_of(name):
    e=next(x for x in layout['entries'] if x['path'].endswith(name))
    return d._decompress_entry(data,layout['data_base'],e)
raw=raw_of('table_25.dat')
cnt=struct.unpack_from('<I',raw,8)[0]
S=127
rows=[raw[14+i*S:14+(i+1)*S] for i in range(cnt)]
def dump(i):
    r=rows[i]
    parts=[]
    for off in range(0,S,4):
        parts.append('%3d:%s'%(off, r[off:off+4].hex()))
    print('row',i)
    for k in range(0,len(parts),8):
        print('   '+'  '.join(parts[k:k+8]))
for i in (7,639,0):
    dump(i)
# u32 lanes
print('\nlane u32 stats (unique, top5):')
for off in range(0,S-3):
    vals=[struct.unpack_from('<I',r,off)[0] for r in rows]
    c=collections.Counter(vals)
    if len(c)<=24:
        print(off, len(c), c.most_common(6))
