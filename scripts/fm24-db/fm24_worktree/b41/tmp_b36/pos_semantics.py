"""Test whether the 8-byte vector after DOB is a 'position competence' vector. GK should peak at one slot."""
import pickle, collections
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
by={}
for r in rows:
    if r[4]: by.setdefault(r[4],r)
GKS=['Manuel Peter Neuer','Thibaut Nicolas Marc Courtois','David de Gea Quintana','Gianluigi Buffon','Iker Casillas']
OUT=['Lionel Andrés Messi Cuccittini','Kylian Mbappé Lottin','Erling Braut Haaland','Sergio Ramos García']
for nm in GKS+OUT:
    r=by.get(nm)
    if not r: print('miss',nm); continue
    s,e=r[0],r[1]; body=d[s:e]
    a=body.find(b'\xff\xff\xff\xff\x00')
    L=int.from_bytes(body[a+5:a+9],'little')
    vec=body[a+9+L+8:a+9+L+16]
    print(f'{nm[:30]:32s} vec={list(vec)}')
