"""Characterize the fixed head of people_db rows: what fields sit at row-relative offsets < 108?"""
import numpy as np, pickle, collections, struct
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
# rem: rows[s+108] = date (91,469/120,000). Check first 108 bytes structure
n=0
for s,e,o,pid,nm in rows[:6]:
    body=d[s:s+120]
    print(f'row {s} len={e-s} pid={pid}')
    for i in range(0,120,16):
        print(f'  {i:3d} ' + ' '.join(f'{b:02x}' for b in body[i:i+16]))
    print()
