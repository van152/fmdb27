"""v2 rows: locate the `53 ff 00 00 01` sub-record marker anywhere and read w/h u16 at +5/+7."""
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
 'Andrés Iniesta Luján':(171,68),'Sergio Ramos García':(184,82)}
mk=b'\x53\xff\x00\x00\x01'
for nm,(h,w) in FACTS.items():
    s,e=by[nm][0],by[nm][1]; body=d[s:e]
    locs=[]; i=body.find(mk)
    while i>=0 and len(locs)<8:
        ww=int.from_bytes(body[i+5:i+7],'little'); hh=int.from_bytes(body[i+7:i+9],'little')
        locs.append((i,ww,hh)); i=body.find(mk,i+1)
    print(f'{nm[:30]:32s} fact w={w} h={h} markers={locs}')
