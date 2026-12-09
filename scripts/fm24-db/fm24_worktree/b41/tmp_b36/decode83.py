import numpy as np, pickle
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/basic_people_db.uncompressed.bin','rb').read()
for nm in ['Lionel Andrés Messi Cuccittini','Kylian Mbappé Lottin','Erling Braut Haaland','Sergio Busquets Burgos','Thibaut Nicolas Marc Courtois','Manuel Peter Neuer','Mohamed Salah Ghaly']:
    for r in rows:
        if r[4]==nm:
            s,e,o,pid,_=r
            body=d[int(s)+int(0):int(s)+83]
            print(f'{nm[:30]:32s} len={int(e)-int(s)}')
            print('   ', body.hex(' '))
            break
