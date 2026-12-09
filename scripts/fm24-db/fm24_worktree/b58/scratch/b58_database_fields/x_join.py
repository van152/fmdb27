import json, collections, glob, sys, struct
sys.path.insert(0,'<work-root>/fm24_worktree/b58/scripts')
sys.path.insert(0,'<work-root>/fm24/tools/python')
import modding_read_dbdat as d
DB=r'<steam-lib>/steamapps/common/Football Manager 2024/data/database/db/2430/2430_fm'
p,dd,ll=d._entries(DB,'client_db.dat')
e=next(x for x in ll['entries'] if x['path'].endswith('table_25.dat'))
raw=d._decompress_entry(dd,ll['data_base'],e)
cnt=struct.unpack_from('<I',raw,8)[0]; S=127
rows=[raw[14+i*S:14+(i+1)*S] for i in range(cnt)]
duni2row={}
for i,r in enumerate(rows):
    duni=struct.unpack_from('<Q',r,118)[0]
    duni2row[duni]=i
def recs_of(d0):
    t=d0.get('db_changes_table')
    if isinstance(t,dict): return t.get('records',[])
    if isinstance(t,list): return t
    return []
files=sorted(glob.glob(r'<work-root>/fm24/reports/editor_fmf/dbc_decoded/*.json'))
hit=0; miss=0; hits=[]
for P in files:
    d0=json.load(open(P,encoding='utf-8'))
    if not isinstance(d0,dict): continue
    for r in recs_of(d0):
        if not isinstance(r,dict) or 'fields' not in r: continue
        f={x.get('field_code_reversed_candidate'):x for x in r['fields']}
        tt=f.get('dtty',{}).get('value',{}).get('value')
        if tt!=25: continue
        du=f.get('duni',{}).get('value',{}).get('value')
        if du in duni2row:
            hit+=1
            hits.append((P.split('\\')[-1].split('/')[-1], duni2row[du], f.get('prty',{}).get('value',{}).get('value'), f.get('nwvl',{}).get('value',{})))
        else: miss+=1
print('hit',hit,'miss',miss)
seen=collections.Counter()
for fn,row,prop,nv in hits:
    cc=prop.to_bytes(4,'big').decode('ascii',errors='replace') if isinstance(prop,int) else str(prop)
    seen[(row,cc)]+=1
for (row,cc),n in seen.most_common(40):
    ex=next(h for h in hits if h[1]==row and (h[2].to_bytes(4,'big').decode('ascii',errors='replace') if isinstance(h[2],int) else str(h[2]))==cc)
    print('row',row,cc,'x%d'%n,'value=',repr(ex[3].get('value'))[:70], ex[3].get('type_name'))
