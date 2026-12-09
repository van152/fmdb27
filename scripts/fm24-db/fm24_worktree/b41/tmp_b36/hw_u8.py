"""Joint scan: find row-relative offsets where BOTH weight u8 and height u8 match for many players."""
import pickle, collections
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
FACTS={
 'Lionel Andrés Messi Cuccittini':(169,67),'Kylian Mbappé Lottin':(178,73),
 'Sergio Busquets Burgos':(189,76),'David de Gea Quintana':(192,76),
 'Erling Braut Haaland':(195,88),'Jude Victor William Bellingham':(186,75),
 'Thibaut Nicolas Marc Courtois':(199,96),'Manuel Peter Neuer':(193,92),
 'Joshua Walter Kimmich':(177,75),'Mohamed Salah Ghaly':(175,71),
 'Andrés Iniesta Luján':(171,68),'Gerard Piqué Bernabéu':(194,85),
 'Sergio Ramos García':(184,82),'Zinedine Yazid Zidane':(185,80),
 'David Robert Joseph Beckham':(183,75),'Paolo Cesare Maldini':(186,85),
 'Wayne Mark Rooney':(176,83),'Frank James Lampard Jr.':(184,88),
 'Steven George Gerrard':(185,83),'Carles Puyol Saforcada':(178,80),
 'Sir Alexander Chapman Ferguson':(180,79),'Didier Yves Drogba Tébily':(188,91),
}
by={}
for r in rows:
    if r[4]: by.setdefault(r[4],r)
# try both orders (w,h) and (h,w) at every offset; count matches where both equal facts (allow +-0)
agg=collections.Counter(); agg2=collections.Counter()
N=0
for nm,(h,w) in FACTS.items():
    r=by.get(nm)
    if not r: continue
    N+=1
    s,e=r[0],r[1]
    body=d[s:e]
    for off in range(0,len(body)-1):
        a,b=body[off],body[off+1]
        if a==w and b==h: agg[off]+=1
        if a==h and b==w: agg2[off]+=1
print('players',N)
print('(weight,height) exact joint hits:',[(o,c) for o,c in agg.most_common(8)])
print('(height,weight) exact joint hits:',[(o,c) for o,c in agg2.most_common(8)])
