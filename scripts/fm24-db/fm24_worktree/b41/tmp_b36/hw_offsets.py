"""Find where height/weight live for rows lacking the `53 ff 00 00 01` marker."""
import numpy as np, pickle, collections
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
# With marker: +131 w, +133 h. Missi has marker. Check Pique (no marker at 126)
for nm in ['Gerard Piqué Bernabéu','Zinedine Yazid Zidane','David Robert Joseph Beckham','Paolo Cesare Maldini']:
    r=[x for x in rows if x[4]==nm][0]
    s,e,o,pid,_=r
    body=d[s:e]
    print(f'=== {nm} len={e-s}')
    # find marker anywhere
    mi=body.find(b'\x53\xff\x00\x00\x01')
    print('  marker at',mi)
    # search for plausible height (170..205) & weight (55..105) u16 pair adjacent
    for off in range(0,len(body)-4):
        h=int.from_bytes(body[off:off+2],'little'); w=int.from_bytes(body[off:off+2],'little')
    # print 100..200 region
    print('  104..200:', ' '.join(f'{b:02x}' for b in body[104:200]))
