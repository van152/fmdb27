"""Print row-relative bytes around 128..140 for the 22 known players and compare to height/weight."""
import pickle
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
FACTS={
 'Lionel Andrés Messi Cuccittini':(170,72),'Kylian Mbappé Lottin':(178,73),
 'Sergio Busquets Burgos':(189,76),'David de Gea Quintana':(192,76),
 'Erling Braut Haaland':(195,88),'Jude Victor William Bellingham':(186,75),
 'Thibaut Nicolas Marc Courtois':(199,96),'Manuel Peter Neuer':(193,92),
 'Joshua Walter Kimmich':(177,75),'Mohamed Salah Ghaly':(175,71),
 'Andrés Iniesta Luján':(171,68),'Gerard Piqué Bernabéu':(194,85),
 'Sergio Ramos García':(184,82),'Zinedine Yazid Zidane':(185,80),
 'David Robert Joseph Beckham':(180,75),'Paolo Cesare Maldini':(186,85),
 'Wayne Mark Rooney':(176,83),'Frank James Lampard Jr.':(184,88),
 'Steven George Gerrard':(185,83),'Carles Puyol Saforcada':(178,80),
 'Sir Alexander Chapman Ferguson':(180,79),'Didier Yves Drogba Tébily':(188,91),
}
by={}
for r in rows:
    if r[4]: by.setdefault(r[4],r)
print(f'{"name":34s} {"h":>4s} {"w":>4s}  bytes 126..142')
for nm,(h,w) in FACTS.items():
    r=by.get(nm)
    if not r: print('MISS',nm); continue
    s=r[0]
    seg=d[s+126:s+142]
    print(f'{nm[:32]:34s} {h:4d} {w:4d}  '+' '.join(f'{b:02x}' for b in seg))
