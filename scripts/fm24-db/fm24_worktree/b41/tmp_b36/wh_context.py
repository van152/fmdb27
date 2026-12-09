"""For each of 22 players: brute-force locate (w,h) and print 24 bytes of leading context + offsets."""
import sys, pickle
sys.stdout.reconfigure(encoding='utf-8',errors='replace')
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
by={}
for r in rows:
    if r[4]: by.setdefault(r[4],r)
FACTS={'Lionel Andrés Messi Cuccittini':(169,67),'Kylian Mbappé Lottin':(178,73),
 'Sergio Busquets Burgos':(189,76),'David de Gea Quintana':(192,76),
 'Erling Braut Haaland':(195,94),'Jude Victor William Bellingham':(186,75),
 'Thibaut Nicolas Marc Courtois':(200,96),'Manuel Peter Neuer':(193,93),
 'Joshua Walter Kimmich':(177,75),'Mohamed Salah Ghaly':(175,72),
 'Andrés Iniesta Luján':(171,68),'Gerard Piqué Bernabéu':(194,85),
 'Sergio Ramos García':(184,82),'Zinedine Yazid Zidane':(185,80),
 'David Robert Joseph Beckham':(183,75),'Paolo Cesare Maldini':(187,85),
 'Wayne Mark Rooney':(178,83),'Frank James Lampard Jr.':(184,88),
 'Steven George Gerrard':(185,83),'Carles Puyol Saforcada':(178,80),
 'Sir Alexander Chapman Ferguson':(180,79),'Didier Yves Drogba Tébily':(188,91)}
for nm,(h,w) in FACTS.items():
    s,e=by[nm][0],by[nm][1]; body=d[s:e]
    hits=[off for off in range(0,min(400,len(body)-1)) if body[off]==w and body[off+1]==h]
    print(f'{nm[:30]:32s} v={d[s+4]} len={e-s} wh_at={hits[:4]}')
    for off in hits[:2]:
        print('      ctx -16..+8:', ' '.join(f'{b:02x}' for b in body[max(0,off-16):off+8]))
