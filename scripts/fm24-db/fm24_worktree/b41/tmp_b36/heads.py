import sys, pickle
sys.stdout.reconfigure(encoding='utf-8',errors='replace')
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
by={}
for r in rows:
    if r[4]: by.setdefault(r[4],r)
names=['Lionel Andrés Messi Cuccittini','Gerard Piqué Bernabéu','Zinedine Yazid Zidane','David Robert Joseph Beckham','Paolo Cesare Maldini','Wayne Mark Rooney']
for nm in names:
    r=by[nm]; s,e=r[0],r[1]
    print(f'=== {nm} len={e-s} variant={d[s+4]}')
    print('  +0..140:', ' '.join(f'{b:02x}' for b in d[s:s+140]))
