import sys, struct, collections
sys.path.insert(0,'<work-root>/fm24_worktree/b58/scripts')
sys.path.insert(0,'<work-root>/fm24/tools/python')
import modding_read_dbdat as d
DB=r'<steam-lib>/steamapps/common/Football Manager 2024/data/database/db/2430/2430_fm'
def load(arch,name):
    path,data,layout=d._entries(DB,arch)
    e=next(x for x in layout['entries'] if x['path'].endswith(name))
    return d._decompress_entry(data,layout['data_base'],e)
c25=load('client_db.dat','table_25.dat')
s25=load('server_db.dat','table_25.dat')
o25=load('client_db.dat','table_for_old_save_25.dat')
for nm,raw in [('client25',c25),('server25',s25),('oldsave25',o25)]:
    cnt=struct.unpack_from('<I',raw,8)[0]
    print(nm,'len',len(raw),'count',cnt,'version',struct.unpack_from('<H',raw,6)[0],'hdr',raw[:14].hex(),'footer',raw[-8:].hex())
    for stride in range(1,400):
        if 14+cnt*stride+8==len(raw): print('   exact stride',stride)
# compare old-save 123 vs client 127
cnt=7047
o=[o25[14+i*123:14+(i+1)*123] for i in range(cnt)]
c=[c25[14+i*127:14+(i+1)*127] for i in range(cnt)]
print('\nold row0', o[0].hex())
print('cli row0', c[0].hex())
diff=collections.Counter()
for i in range(cnt):
    a,b=o[i],c[i]
    # find longest common prefix/suffix
    p=0
    while p<123 and a[p]==b[p]: p+=1
    s=0
    while s<123-p and a[122-s]==b[126-s]: s+=1
    diff[(p,s)]+=1
print('prefix/suffix common histogram top:',diff.most_common(6))
print('old row0 rdui@114?',struct.unpack_from('<I',o[0],114)[0],'duni@118',o[0][118:126].hex())
