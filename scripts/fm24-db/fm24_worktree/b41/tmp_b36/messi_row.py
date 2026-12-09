"""Full annotated dump of Messi's people_db row with name-anchor-relative offsets."""
import pickle, struct
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
r=[x for x in rows if x[4]=='Lionel Andrés Messi Cuccittini'][0]
s,e,o,pid,nm=r
anchor=d.find(b'\xff\xff\xff\xff\x00\x1f\x00\x00\x00Lionel Andr', s, e)
print('row',s,e,'len',e-s,'pid',pid,'anchor',anchor,'anchor-rel',anchor-s)
body=d[s:e]
ln=struct.unpack_from('<I',body,anchor-s+5)[0]
print('name len',ln,'dob_off rel to row',anchor-s+9+ln)
base=anchor+9+ln+4   # after DOB word, absolute
print('name',d[anchor+9:anchor+9+ln].decode())
for i in range(0,len(body),16):
    abs_=s+i
    rel_after_dob=abs_-base
    print(f'{i:5d} {rel_after_dob:+6d} ' + ' '.join(f'{b:02x}' for b in body[i:i+16]) + '  ' + ''.join(chr(b) if 32<=b<127 else '.' for b in body[i:i+16]))
