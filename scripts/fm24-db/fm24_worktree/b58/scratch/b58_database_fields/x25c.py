import sys, struct, collections
sys.path.insert(0,'<work-root>/fm24_worktree/b58/scripts')
sys.path.insert(0,'<work-root>/fm24/tools/python')
import modding_read_dbdat as d
DB=r'<steam-lib>/steamapps/common/Football Manager 2024/data/database/db/2430/2430_fm'
path,data,layout=d._entries(DB,'client_db.dat')
def raw_of(name):
    e=next(x for x in layout['entries'] if x['path'].endswith(name))
    return d._decompress_entry(data,layout['data_base'],e)
raw=raw_of('table_25.dat')
cnt=struct.unpack_from('<I',raw,8)[0]; S=127
rows=[raw[14+i*S:14+(i+1)*S] for i in range(cnt)]
print('rows',cnt)

# 1. FF run start histogram
starts=collections.Counter(); lens=collections.Counter()
for r in rows:
    i=0
    while i<S:
        if r[i]==0xFF:
            j=i
            while j<S and r[j]==0xFF: j+=1
            starts[(i,j-i)]+=1
            lens[j-i]+=1
            i=j
        else: i+=1
print('FF run (start,len) top 25:')
for k,v in starts.most_common(25): print('  ',k,v)
print('FF run len histogram:',dict(sorted(lens.items())))

# 2. For each offset: count rows with 4-byte FF at this offset
print('\noffset -> rows with u32==0xFFFFFFFF (only >=1000):')
for o in range(S-3):
    n=sum(1 for r in rows if r[o:o+4]==b'\xff\xff\xff\xff')
    if n>=1000: print('  ',o,n)
print('\noffset -> rows with u16==0xFFFF (>=1000):')
for o in range(S-1):
    n=sum(1 for r in rows if r[o:o+2]==b'\xff\xff')
    if n>=3000: print('  ',o,n)
