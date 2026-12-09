"""Locate Messi row true head: search for ordinal 52631 word near row start."""
import pickle, struct
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
r=[x for x in rows if x[4]=='Lionel Andrés Messi Cuccittini'][0]
s,e,o,pid,nm=r
print('row',s,e,'len',e-s,'ord',o)
print('head 200:', d[s:s+200].hex(' '))
# messi ordinal 52631
pat=struct.pack('<I',52631)
i=d.find(pat,s,e)
while i>=0:
    print('ordinal word at',i,'rel',i-s, d[i-8:i+40].hex(' '))
    i=d.find(pat,i+1)
