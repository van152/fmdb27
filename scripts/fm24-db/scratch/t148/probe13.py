import json, struct, collections, sqlite3
from pathlib import Path
b=Path('scratch/t148/out/_t25_server.bin').read_bytes()
cen=json.load(open('scratch/t66/out/census.json',encoding='utf-8'))
rows=cen['sides']['server']['rows']; col=cen['sides']['server']['collections']['+0xc0']
cells=collections.Counter(); viol=0; both=0; dup=0; per_row=collections.Counter()
for i,ev in enumerate(col):
    seen=set()
    for it in ev[6]:
        p=it[0]; tag=b[p]; cat=b[p+1]; m=struct.unpack_from('<I',b,p+2)[0]; p+=6
        for _ in range(m):
            lane=b[p+1]; mn,mx=struct.unpack_from('<II',b,p+4)
            cells[(cat,lane)]+=1
            if (cat,lane) in seen: dup+=1
            seen.add((cat,lane))
            if mn!=0xffffffff and mx!=0xffffffff:
                both+=1
                if mn>mx: viol+=1
            p+=12
print('cells',sorted(cells.items()))
print('both set',both,'min>max violations',viol,'dup cells in row',dup)
codes={'sfCi':1936081769,'sfMi':1936084329,'sfSi':1936085865,'sfCx':1936081784,'sfMx':1936084344,'sfSx':1936085880,
'ssCi':1936933737,'ssMi':1936936297,'ssCx':1936933752,'ssMx':1936936312,
'syCi':1937326953,'syMi':1937329513,'sySi':1937331049,'syCx':1937326968,'syMx':1937329528,'sySx':1937331064}
def cat_of(v):
    if v>1936936296: return 3 if v>1937326952 else 2
    if v<=1936085864 or v<=1936933736: return 1
    return 2
def lane_of(v):
    if v>1936936296:
        return (13 if v>1937331048 else 10) if v>1937329512 else (7 if v>1937326952 else 9)
    if v>1936085864:
        return (6 if v>1936933736 else 11)
    return 8 if v>1936084328 else 5
for c,v in codes.items():
    print(c,v,'->cat',cat_of(v),'lane',lane_of(v))
vars_={}
for c in ['VARd','VARm','VARs','VARt','VARv','HKEd','HKEm','HKEs','HKEt','HKEv']:
    vars_[c]=int.from_bytes(c.encode(),'big')
print(vars_)
print('1447121508+',[ (1447121520+i).to_bytes(4,'big') for i in range(6)])
print('1212892516+',[ (1212892516+i).to_bytes(4,'big') for i in range(6)])
