import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
def u32(p): return int(bb[p])|int(bb[p+1])<<8|int(bb[p+2])<<16|int(bb[p+3])<<24
# --- L2 anchor: cross-check known stadium rdui values found in table_24
# From CLUB_STADIUM.md the Tsti sits at DUNI+26. Our trailer has duni at chain+4 (32-bit).
# Verify the 'repeated u32' triple: rdui, A, A where A=duni low.
ok=0;
for k in range(cnt):
    p=int(chain[k])
    if u32(p)==k and u32(p+4)==u32(p+8): ok+=1
print('strict trailer identity rdui==ordinal AND duni pair equal: %d/%d'%(ok,cnt))
# --- the body field mapping evidence: search table_21 stadium count check on candidate offsets
import json
c=json.load(open('<work-root>/fm24/reports/dbdat_decode/server_tables_census.json',encoding='utf-8'))
for e in c['entries']:
    if e.get('table_id') in (21,25,2,9,10,26,27):
        print(e['table_id'], e['payload_size'], e.get('record_count_header'))
