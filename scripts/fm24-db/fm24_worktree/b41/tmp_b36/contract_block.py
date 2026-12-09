"""Contract block: locate the sub-record that ends with the 2025-12-31 date and decode its layout."""
import pickle, collections
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
by={}
for r in rows:
    if r[4]: by.setdefault(r[4],r)
byname={}
for nm in ('Lionel Andrés Messi Cuccittini','Sergio Busquets Burgos','Jordi Alba Ramos'):
    if nm in by:
        s,e=by[nm][0],by[nm][1]
        print(f'=== {nm} len={e-s}')
        for i in range(540, min(700,e-s), 16):
            print(f'  {i:4d} ' + ' '.join(f'{b:02x}' for b in d[s+i:s+i+16]))
