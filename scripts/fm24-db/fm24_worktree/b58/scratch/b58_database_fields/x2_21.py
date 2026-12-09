import sys, struct, collections
sys.path.insert(0,'<work-root>/fm24_worktree/b58/scripts')
sys.path.insert(0,'<work-root>/fm24/tools/python')
import modding_read_dbdat as d
DB=r'<steam-lib>/steamapps/common/Football Manager 2024/data/database/db/2430/2430_fm'
path,data,layout=d._entries(DB,'client_db.dat')
def raw_of(name,arch='client_db.dat'):
    p,dd,ll=d._entries(DB,arch)
    e=next(x for x in ll['entries'] if x['path'].endswith(name))
    return d._decompress_entry(dd,ll['data_base'],e)

for name,S in [('table_2.dat',43),('table_21.dat',38)]:
    raw=raw_of(name)
    cnt=struct.unpack_from('<I',raw,8)[0]
    print('==',name,'count',cnt,'stride',S)
    rows=[raw[14+i*S:14+(i+1)*S] for i in range(cnt)]
    for i in (0,1,316,540):
        if i<cnt: print('  row',i,rows[i].hex())
    print('  per-offset unique:')
    for o in range(S):
        c=collections.Counter(r[o] for r in rows)
        print('   %2d u=%-3d zero=%-6d top=%s'%(o,len(c),c.get(0,0),c.most_common(3)))
