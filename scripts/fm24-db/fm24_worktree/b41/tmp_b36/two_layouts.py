"""Validate both layouts: v1 @+104/105/106 (ff,w,h) and v2 @+126 marker then +131 w,+133 h."""
import sys, pickle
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
ok=0; tot=0; details=[]
for nm,(h,w) in FACTS.items():
    r=by.get(nm)
    if not r: continue
    s,e=r[0],r[1]; body=d[s:e]; tot+=1
    v=d[s+4]
    got=None
    # v1 pattern: bytes at 104..106 = ff, w, h
    if body[104]==0xff and body[105]==w and body[106]==h: got=('v1@105/106',body[105],body[106])
    # v2 pattern
    if body[126]==0x53 and body[127]==0xff and body[128]==0 and body[129]==0 and body[130]==1:
        ww=int.from_bytes(body[131:133],'little'); hh=int.from_bytes(body[133:135],'little')
        if ww==w and hh==h: got=('v2@131/133',ww,hh)
        elif absent := None: pass
    # gerrard/lampard have padding shift: check +108/+109/+110
    if got is None and body[108]==0xff and body[109]==w and body[110]==h: got=('v1b@109/110',body[109],body[110])
    if got is None and body[109]==0xff and body[110]==w and body[111]==h: got=('v1c@110/111',body[110],body[111])
    if got: ok+=1
    details.append((nm,v,got))
print('exact matches',ok,'/',tot)
for x in details: print(' ',x)
