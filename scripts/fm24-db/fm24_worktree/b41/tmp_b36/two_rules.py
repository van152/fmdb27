"""Validate both extraction rules on all 22 facts (no hardcoded offsets)."""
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
 'Steven George Gerrard':(186,79),'Carles Puyol Saforcada':(178,80),
 'Sir Alexander Chapman Ferguson':(182,77),'Didier Yves Drogba Tébily':(189,91)}
R1=b'\x53\xff\x00\x00\x01'          # v2: +5 u16 w, +7 u16 h
R2=b'\x01\x00\x6c\x07\x00\xff'      # v1: +6 u8 f, +7 00, +8 u8 w, +9 u8 h
okc=0
for nm,(h,w) in FACTS.items():
    s,e=by[nm][0],by[nm][1]; body=d[s:e]; v=d[s+4]
    res=[]
    i=body.find(R1)
    while i>=0:
        ww=int.from_bytes(body[i+5:i+7],'little'); hh=int.from_bytes(body[i+7:i+9],'little')
        res.append(('R1',i,ww,hh)); i=body.find(R1,i+1)
    i=body.find(R2)
    while i>=0:
        ff=body[i+6]; ww=body[i+8]; hh=body[i+9]
        res.append(('R2',i,ww,hh)); i=body.find(R2,i+1)
    good=[r for r in res if r[2]==w and r[3]==h]
    okc+= 1 if good else 0
    print(f'{nm[:30]:32s} v={v} fact({w},{h}) rules={res} MATCH={good}')
print('exact',okc,'/',len(FACTS))
