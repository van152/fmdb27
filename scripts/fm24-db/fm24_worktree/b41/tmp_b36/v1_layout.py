"""Variant-1 rows: identify the real height/weight slot by matching all 22 facts with a marker-agnostic joint search."""
import sys, pickle, collections
sys.stdout.reconfigure(encoding='utf-8',errors='replace')
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
by={}
for r in rows:
    if r[4]: by.setdefault(r[4],r)
FACTS={'Lionel Andrés Messi Cuccittini':(169,67),'Kylian Mbappé Lottin':(178,73),
 'Sergio Busquets Burgos':(189,76),'David de Gea Quintana':(192,76),
 'Erling Braut Haaland':(195,88),'Jude Victor William Bellingham':(186,75),
 'Thibaut Nicolas Marc Courtois':(199,96),'Manuel Peter Neuer':(193,92),
 'Joshua Walter Kimmich':(177,75),'Mohamed Salah Ghaly':(175,71),
 'Andrés Iniesta Luján':(171,68),'Gerard Piqué Bernabéu':(194,85),
 'Sergio Ramos García':(184,82),'Zinedine Yazid Zidane':(185,80),
 'David Robert Joseph Beckham':(183,75),'Paolo Cesare Maldini':(186,85),
 'Wayne Mark Rooney':(176,83),'Frank James Lampard Jr.':(184,88),
 'Steven George Gerrard':(185,83),'Carles Puyol Saforcada':(178,80),
 'Sir Alexander Chapman Ferguson':(180,79),'Didier Yves Drogba Tébily':(188,91)}
# group by variant
for variant in (1,2,3):
    sub={nm:by[nm] for nm in FACTS if nm in by and d[by[nm][0]+4]==variant}
    if not sub: continue
    agg=collections.Counter()
    for nm,r in sub.items():
        h,w=FACTS[nm]
        s,e=r[0],r[1]; body=d[s:e]
        for off in range(0,min(400,len(body)-1)):
            if body[off]==w and body[off+1]==h: agg[off]+=1
    print(f'variant {variant}: n={len(sub)} joint hits', agg.most_common(6))
