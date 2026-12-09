"""Variant-1: find the pair (w,h) at fixed offset. Search at +107 area for all 10 v1 players."""
import sys, pickle
sys.stdout.reconfigure(encoding='utf-8',errors='replace')
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
by={}
for r in rows:
    if r[4]: by.setdefault(r[4],r)
FACTS={'Gerard Piqué Bernabéu':(194,85),'Zinedine Yazid Zidane':(185,80),
 'David Robert Joseph Beckham':(183,75),'Paolo Cesare Maldini':(186,85),
 'Wayne Mark Rooney':(176,83),'Frank James Lampard Jr.':(184,88),
 'Steven George Gerrard':(185,83),'Carles Puyol Saforcada':(178,80),
 'Sir Alexander Chapman Ferguson':(180,79),'Didier Yves Drogba Tébily':(188,91)}
for nm,(h,w) in FACTS.items():
    r=by.get(nm)
    if not r: continue
    s,e=r[0],r[1]; body=d[s:e]
    seg=body[100:125]
    print(f'{nm[:32]:34s} w={w} h={h}  +100..125: '+' '.join(f'{b:02x}' for b in seg))
