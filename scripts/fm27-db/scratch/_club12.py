import sys,struct; sys.path.insert(0,'scripts')
import w2_02_roundtrip as R
from w2_01_grammar import PROGRAMS
arch, member, payload = R._load_numbered('server_db.dat', R.CLUB_TID)
count, end = R.numbered_header(payload)
flag = payload[R.HEADER_END]; ops = PROGRAMS[('server', R.CLUB_TID)][flag]
tree, q = R.parse_tree(ops, payload, R.HEADER_END + 1, end)
orig_row0=payload[R.HEADER_END+1:q]
print('row0 len',len(orig_row0))
same=R.rebuild_numbered_with_row0(payload,orig_row0,q)
print('identity rebuild == original:',same==payload)
strs=[n for n in tree if n[0]=='str']; strs[0][2]=strs[0][2]+' [W2-02]'
row0=bytearray(); R.encode_tree(tree,row0)
newp=R.rebuild_numbered_with_row0(payload,bytes(row0),q)
print('delta',len(newp)-len(payload))
c2,e2=R.numbered_header(newp)
tree2,q2=R.parse_tree(ops,newp,R.HEADER_END+1,e2)
got=[n for n in tree2 if n[0]=='str'][0][2]
print('readback',repr(got))
print('footer intact',newp[e2:e2+5]==b'\x00\x00\x00\x00\x01')
