"""Search height/weight in FULL people_db rows (not just 512B after DOB)."""
import numpy as np, pickle, collections
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
by_name={}
for i,(s,e,o,pid,nm) in enumerate(rows):
    if nm: by_name.setdefault(nm,i)
FACTS={
 'Lionel Andrés Messi Cuccittini':(170,72),
 'Kylian Mbappé Lottin':(178,73),
 'Sergio Busquets Burgos':(189,76),
 'David de Gea Quintana':(192,76),
 'Erling Braut Haaland':(195,88),
 'Jude Victor William Bellingham':(186,75),
 'Thibaut Nicolas Marc Courtois':(199,96),
 'Manuel Peter Neuer':(193,92),
 'Joshua Walter Kimmich':(177,75),
 'Mohamed Salah Ghaly':(175,71),
 'Andrés Iniesta Luján':(171,68),
 'Gerard Piqué Bernabéu':(194,85),
 'Sergio Ramos García':(184,82),
 'Zinedine Yazid Zidane':(185,80),
 'David Robert Joseph Beckham':(180,75),
 'Paolo Cesare Maldini':(186,85),
 'Wayne Mark Rooney':(176,83),
 'Frank James Lampard Jr.':(184,88),
 'Steven George Gerrard':(185,83),
 'Carles Puyol Saforcada':(178,80),
 'Sir Alexander Chapman Ferguson':(180,79),
 'Didier Yves Drogba Tébily':(188,91),
}
print('names resolvable:',sum(1 for n in FACTS if n in by_name),'/',len(FACTS))
hits=collections.Counter(); hitsw=collections.Counter(); tot=0
lenstat={}
for nm,(h,w) in FACTS.items():
    i=by_name.get(nm)
    if i is None: print('MISS',nm); continue
    s,e,o,pid,_=rows[i]
    L=e-s; lenstat[nm]=L
    body=d[s:e]; tot+=1
    for hv,wv,tag in ((h,h,w),):
        pass
    # u16 LE height anywhere; also x10 form
    for off in range(0,L-1):
        if body[off]==h and body[off+1]==0: hits[off]+=1
        if body[off]==w and body[off+1]==0: hitsw[off]+=1
print('sample',tot)
print('row len median',sorted(lenstat.values())[len(lenstat)//2])
print('height u16 offset hits>=3:',[(o,c) for o,c in hits.items() if c>=3])
print('weight u16 offset hits>=3:',[(o,c) for o,c in hitsw.items() if c>=3])
