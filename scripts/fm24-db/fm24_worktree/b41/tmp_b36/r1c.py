"""Unified R1 anchor: `<any byte> ff 00 00 01 <u16 w> <u16 h>`; validate 22 facts and coverage."""
import sys, pickle, collections
sys.stdout.reconfigure(encoding='utf-8',errors='replace')
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
by={}
for r in rows:
    if r[4]: by.setdefault(r[4],r)
FACTS=(('Lionel Andrés Messi Cuccittini',169,67),('Kylian Mbappé Lottin',178,73),
 ('Sergio Busquets Burgos',189,76),('David de Gea Quintana',192,76),
 ('Erling Braut Haaland',195,94),('Jude Victor William Bellingham',186,75),
 ('Thibaut Nicolas Marc Courtois',200,96),('Manuel Peter Neuer',193,93),
 ('Joshua Walter Kimmich',177,75),('Mohamed Salah Ghaly',175,72),
 ('Andrés Iniesta Luján',171,68),('Sergio Ramos García',184,82))
def find_v2(body):
    out=[]
    for i in range(len(body)-9):
        if body[i+1:i+5]==b'\xff\x00\x00\x01':
            w=int.from_bytes(body[i+5:i+7],'little'); h=int.from_bytes(body[i+7:i+9],'little')
            if 40<=w<=200 and 120<=h<=250: out.append((body[i],i,w,h))
    return out
ok=0
for nm,h,w in FACTS:
    s,e=by[nm][0],by[nm][1]; body=d[s:e]
    f=find_v2(body)
    good=[x for x in f if x[2]==w and x[3]==h]
    ok+=bool(good)
    print(f'{nm[:30]:32s} v={d[s+4]} fact({w},{h}) v2hits={f} MATCH={bool(good)}')
print('v2 rule exact',ok,'/',len(FACTS))
