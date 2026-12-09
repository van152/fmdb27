"""Robust: locate anchor where the name decodes to the row's name, then read DOB+8..+22."""
import pickle, struct
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
by={}
for r in rows:
    if r[4]: by.setdefault(r[4],r)
def vec_for(nm):
    s,e=by[nm][0],by[nm][1]; body=d[s:e]
    i=0
    while True:
        a=body.find(b'\xff\xff\xff\xff\x00', i)
        if a<0: return None
        L=int.from_bytes(body[a+5:a+9],'little')
        if 2<=L<=80 and a+9+L+4<=len(body):
            try:
                txt=body[a+9:a+9+L].decode('utf-8')
            except UnicodeDecodeError:
                txt=None
            if txt==nm:
                base=a+9+L+4
                return list(body[base:base+16])
        i=a+1
for nm in ['Manuel Peter Neuer','Thibaut Nicolas Marc Courtois','David de Gea Quintana','Lionel Andrés Messi Cuccittini','Kylian Mbappé Lottin','Erling Braut Haaland','Sergio Ramos García','Mohamed Salah Ghaly']:
    print(f'{nm[:30]:32s} {vec_for(nm)}')
