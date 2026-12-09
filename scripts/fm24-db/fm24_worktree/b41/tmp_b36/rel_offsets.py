"""Global validation of row-relative slots; per-anchored-row DOB-relative offsets."""
import numpy as np, pickle, json, collections
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
def is_date(v):
    y=v>>16; doy=v&0xffff
    return 1900<=y<=2035 and 1<=doy<=366
for rel in (104,108,112,403,408,416,433,437,579,583,598,662,713,1509):
    hits=sent=other=0
    for s,e,o,pid,nm in rows[:120000]:
        v=int.from_bytes(d[s+rel:s+rel+4],'little')
        if is_date(v): hits+=1
        elif v in (0,0xFFFFFFFF): sent+=1
        else: other+=1
    print(f'rel{rel}: date={hits} null={sent} other={other}')
