"""v1 rows: exhaustive w,h pair search over the whole row, report all candidate offsets for each player."""
import sys, pickle, collections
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
    r=by[nm]; s,e=r[0],r[1]; body=d[s:e]
    hits=[]
    for off in range(0,len(body)-1):
        if body[off]==w and body[off+1]==h: hits.append(('wh',off))
        if body[off]==h and body[off+1]==w: hits.append(('hw',off))
    print(f'{nm[:32]:34s} w={w} h={h} hits={hits[:8]}')
