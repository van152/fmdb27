"""Dump +40..+100 for 8 players grouped by role to see if +49..+59 / +71..+79 encode positions."""
import pickle
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
by={}
for r in rows:
    if r[4]: by.setdefault(r[4],r)
for nm,role in [('Manuel Peter Neuer','GK'),('David de Gea Quintana','GK'),('Thibaut Nicolas Marc Courtois','GK'),
   ('Paolo Cesare Maldini','CB'),('Carles Puyol Saforcada','CB'),('Sergio Ramos García','CB'),
   ('Joshua Walter Kimmich','DM'),('Andrés Iniesta Luján','CM'),('Lionel Andrés Messi Cuccittini','AM'),
   ('Mohamed Salah Ghaly','RW'),('Kylian Mbappé Lottin','ST'),('Erling Braut Haaland','ST')]:
    s,e=by[nm][0],by[nm][1]; body=d[s:e]
    print(f'{nm[:26]:28s} {role:3s} +40..+62: '+' '.join(f'{b:02x}' for b in body[40:62]) + '   +71..+80: '+' '.join(f'{b:02x}' for b in body[71:80]))
