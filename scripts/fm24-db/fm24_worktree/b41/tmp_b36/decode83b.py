import numpy as np, pickle
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
W=np.load(r'D:/tmp/fm24-wtb36/tmp_b36/basic_walk.npy')
basic={int(w[3]):(int(w[0]),int(w[1]),int(w[2])) for w in W}
d=open(r'D:/tmp/fm24/archive/people_bins/basic_people_db.uncompressed.bin','rb').read()
for nm in ['Lionel Andrés Messi Cuccittini','Kylian Mbappé Lottin','Erling Braut Haaland','Sergio Busquets Burgos','Thibaut Nicolas Marc Courtois','Manuel Peter Neuer','Mohamed Salah Ghaly','Jude Victor William Bellingham','Joshua Walter Kimmich','David de Gea Quintana']:
    for r in rows:
        if r[4]==nm:
            b=basic[int(r[3])]
            body=d[b[0]:b[1]]
            print(f'{nm[:30]:32s} pid={int(r[3])} len={b[1]-b[0]}')
            print('   ', body.hex(' '))
            break
