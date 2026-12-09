"""v1: is the w/h pair always preceded by 0xff at some offset with the pattern `ff <w> <h>`?"""
import sys, pickle
sys.stdout.reconfigure(encoding='utf-8',errors='replace')
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
by={}
for r in rows:
    if r[4]: by.setdefault(r[4],r)
FACTS={'Gerard Piqué Bernabéu':(194,85),'Zinedine Yazid Zidane':(185,80),
 'David Robert Joseph Beckham':(183,75),'Paolo Cesare Maldini':(187,85),
 'Wayne Mark Rooney':(178,83),'Frank James Lampard Jr.':(184,88),
 'Steven George Gerrard':(185,83),'Carles Puyol Saforcada':(178,80),
 'Sir Alexander Chapman Ferguson':(180,79),'Didier Yves Drogba Tébily':(188,91)}
for nm,(h,w) in FACTS.items():
    s,e=by[nm][0],by[nm][1]; body=d[s:e]
    # find `ff <w> <h>`
    hits=[]; i=body.find(bytes([0xff,w,h]))
    while i>=0 and len(hits)<5:
        hits.append(i); i=body.find(bytes([0xff,w,h]),i+1)
    print(f'{nm[:30]:32s} w={w} h={h} ff-wh at={hits}')
    if not hits:
        print('    bytes 100..126:', ' '.join(f'{b:02x}' for b in body[100:126]))
