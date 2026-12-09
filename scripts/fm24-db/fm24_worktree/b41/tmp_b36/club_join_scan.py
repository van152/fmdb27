"""For 22 named players: locate oracle club duni and hist join date inside the row; group by variant."""
import sys, pickle, collections, datetime
sys.stdout.reconfigure(encoding='utf-8',errors='replace')
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
oracle=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/hist_oracle.pkl','rb'))
full=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/hist_full.pkl','rb'))
by={}
for r in rows:
    if r[4]: by.setdefault(r[4],r)
NAMES=['Lionel Andrés Messi Cuccittini','Kylian Mbappé Lottin','Sergio Busquets Burgos','David de Gea Quintana',
 'Erling Braut Haaland','Jude Victor William Bellingham','Thibaut Nicolas Marc Courtois','Manuel Peter Neuer',
 'Joshua Walter Kimmich','Mohamed Salah Ghaly','Andrés Iniesta Luján','Gerard Piqué Bernabéu',
 'Sergio Ramos García','Zinedine Yazid Zidane','David Robert Joseph Beckham','Paolo Cesare Maldini',
 'Wayne Mark Rooney','Frank James Lampard Jr.','Steven George Gerrard','Carles Puyol Saforcada',
 'Sir Alexander Chapman Ferguson','Didier Yves Drogba Tébily']
club_off=collections.defaultdict(collections.Counter)
for nm in NAMES:
    r=by.get(nm)
    if not r: continue
    s,e,o,pid,_=r; body=d[s:e]; v=d[s+4]
    oc=oracle.get(pid)
    if not oc:
        print(f'{nm[:30]:32s} pid={pid} NO ORACLE'); continue
    pat=oc['club'].to_bytes(4,'little')
    locs=[i for i in range(len(body)) if body[i:i+4]==pat]
    # also team-level (Miami 63234)
    print(f'{nm[:30]:32s} v={v} oracleclub={oc["club"]} offs={locs[:6]}')
    for L in locs: club_off[(v,L)][nm]+=1
print()
print('club offset by variant:', {k:len(v) for k,v in sorted(club_off.items())})
