"""Find Messi/Busquets contract expiry (2025-12-31, doy 365) offsets."""
import pickle
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
by={}
for r in rows:
    if r[4]: by.setdefault(r[4],r)
target=((2025<<16)|365).to_bytes(4,'little')
print('target bytes',target.hex(' '))
for nm in ['Lionel Andrés Messi Cuccittini','Sergio Busquets Burgos','Kylian Mbappé Lottin','Erling Braut Haaland']:
    s,e=by[nm][0],by[nm][1]
    body=d[s:e]
    locs=[]; i=body.find(target)
    while i>=0 and len(locs)<6:
        locs.append(i); i=body.find(target,i+1)
    print(f'{nm[:30]:32s} len={e-s} 2025-12-31 at {locs}')
    for L in locs[:2]:
        print('    ctx:', ' '.join(f'{b:02x}' for b in body[max(0,L-16):L+12]))
