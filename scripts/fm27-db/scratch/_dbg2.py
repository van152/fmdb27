import sys,struct; sys.path.insert(0,'scripts')
import w2_02_roundtrip as R
from w2_01_grammar import PROGRAMS
for (a,t) in sorted(PROGRAMS):
    arch,mem,pl=R._load_numbered(f'{a}_db.dat',t)
    c,e=R.numbered_header(pl)
    if not c: print(a,t,'empty'); continue
    fl=pl[R.HEADER_END]
    o=PROGRAMS[(a,t)][fl]
    try:
        tr,q=R.parse_tree(o,pl,R.HEADER_END+1,e)
        pb=bytearray(); R.encode_tree(tr,pb)
        ok=bytes(pb)==pl[R.HEADER_END+1:q]
        print(a,t,'flag',fl,'row0 re-encode','OK' if ok else 'MISMATCH', f'({len(pb)} vs {q-(R.HEADER_END+1)})')
    except Exception as ex:
        print(a,t,'ERR',type(ex).__name__,str(ex)[:80])
