"""Is the row head fixed-length? name_anchor - row_start for known players."""
import pickle, json, numpy as np
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
names=['Lionel Andrés Messi Cuccittini','Kylian Mbappé Lottin','Sergio Busquets Burgos','David de Gea Quintana','Erling Braut Haaland','Jude Victor William Bellingham','Thibaut Nicolas Marc Courtois','Manuel Peter Neuer','Joshua Walter Kimmich','Mohamed Salah Ghaly','Andrés Iniesta Luján','Gerard Piqué Bernabéu','Sergio Ramos García','Zinedine Yazid Zidane','David Robert Joseph Beckham','Paolo Cesare Maldini','Wayne Mark Rooney','Frank James Lampard Jr.','Steven George Gerrard','Carles Puyol Saforcada','Sir Alexander Chapman Ferguson','Didier Yves Drogba Tébily']
by_name={}
for i,r in enumerate(rows):
    if r[4]: by_name.setdefault(r[4],i)
out=[]
for nm in names:
    i=by_name.get(nm)
    if i is None: print('MISS',nm); continue
    s,e,o,pid,nm2=rows[i]
    a=d.find(b'\xff\xff\xff\xff\x00', s, e)
    # verify name matches
    import struct
    L=struct.unpack_from('<I',d,a+5)[0]
    nm3=d[a+9:a+9+L].decode('utf-8','replace')
    out.append((nm, e-s, a-s, L, nm3==nm))
    print(f'{nm[:32]:34s} len={e-s:5d} name_rel={a-s:5d} namelen={L} ok={nm3==nm}')
print('name_rel set:', sorted(set(x[2] for x in out)))
