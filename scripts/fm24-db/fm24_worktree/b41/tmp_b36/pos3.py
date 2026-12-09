"""Correct offset: the 8-byte 1..20 vector sits at DOB+4+8 (i.e., after nation..u32 slot block)."""
import pickle
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
by={}
for r in rows:
    if r[4]: by.setdefault(r[4],r)
def anchor(nm):
    s,e=by[nm][0],by[nm][1]; body=d[s:e]; i=0
    while True:
        a=body.find(b'\xff\xff\xff\xff\x00', i)
        if a<0: return None
        L=int.from_bytes(body[a+5:a+9],'little')
        if 2<=L<=80 and a+9+L+4<=len(body):
            try: txt=body[a+9:a+9+L].decode('utf-8')
            except UnicodeDecodeError: txt=None
            if txt==nm: return body, a+9+L
        i=a+1
for nm,pos in [('Manuel Peter Neuer','GK'),('Thibaut Nicolas Marc Courtois','GK'),('David de Gea Quintana','GK'),
               ('Lionel Andrés Messi Cuccittini','AM/RW'),('Kylian Mbappé Lottin','ST'),('Erling Braut Haaland','ST'),
               ('Mohamed Salah Ghaly','RW'),('Joshua Walter Kimmich','DM/RB'),('Andrés Iniesta Luján','CM'),
               ('Paolo Cesare Maldini','CB'),('Carles Puyol Saforcada','CB'),('Sergio Ramos García','CB')]:
    body,dob=anchor(nm)
    print(f'{nm[:30]:32s} {pos:7s} dob+8..+20={list(body[dob+8:dob+20])}')
