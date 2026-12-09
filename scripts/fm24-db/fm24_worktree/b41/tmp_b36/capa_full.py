"""CA/PA: row head 5x u16 at +5..+14 for v2, and where for v1? Validate against known peaks."""
import sys, pickle, collections
sys.stdout.reconfigure(encoding='utf-8',errors='replace')
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
by={}
for r in rows:
    if r[4]: by.setdefault(r[4],r)
for nm in ['Lionel Andrés Messi Cuccittini','Kylian Mbappé Lottin','Erling Braut Haaland',
           'Thibaut Nicolas Marc Courtois','Manuel Peter Neuer','Mohamed Salah Ghaly',
           'Gerard Piqué Bernabéu','Zinedine Yazid Zidane','David Robert Joseph Beckham']:
    r=by.get(nm)
    if not r: continue
    s,e=r[0],r[1]; body=d[s:e]
    v=d[s+4]
    five=[int.from_bytes(body[5+2*i:7+2*i],'little') for i in range(5)]
    # v1 rows: are the 5 u16 at +5 too?
    print(f'{nm[:30]:32s} v={v} head5={five}  +5..15 raw={body[5:15].hex(" ")}')
