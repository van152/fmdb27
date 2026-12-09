import sys, pickle, collections
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
by={}
for r in rows:
    if r[4]: by.setdefault(r[4],r)
marker=b'\x53\xff\x00\x00\x01'
have=[]; miss=[]
for nm,r in by.items():
    s,e=r[0],r[1]
    if e-s<600: continue
    (have if d[s+126:s+131]==marker else miss).append(nm)
print('with marker',len(have),'without',len(miss))
for nm in have[:30]:
    s,e=by[nm][0],by[nm][1]
    w=int.from_bytes(d[s+131:s+133],'little'); h=int.from_bytes(d[s+133:s+135],'little')
    print(f'{nm[:34]:36s} w={w} h={h}')
