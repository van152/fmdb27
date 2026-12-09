"""Decode the u8 attribute block layout inside people_db long rows."""
import pickle, collections, numpy as np
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
print('rows[45]..[48]:')
for s,e,o,pid,nm in rows[45:49]:
    print(f'  pid={pid} name={nm!r} len={e-s}')
    print('   ', d[s:e][:200].hex(' '))
