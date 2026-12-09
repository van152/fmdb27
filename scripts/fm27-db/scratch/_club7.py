import sys,struct; sys.path.insert(0,'scripts')
import w2_02_roundtrip as R
from w2_01_grammar import PROGRAMS
import w2_02_containers as C
arch, member, payload = R._load_numbered('server_db.dat', R.CLUB_TID)
count, end = R.numbered_header(payload)
flag = payload[R.HEADER_END]; ops = PROGRAMS[('server', R.CLUB_TID)][flag]
tree, q = R.parse_tree(ops, payload, R.HEADER_END + 1, end)
probe=bytearray(); R.encode_tree(tree,probe)
print('row0 reencode identical', bytes(probe)==payload[R.HEADER_END+1:q], 'q',q)
strs=[n for n in tree if n[0]=='str']; node=strs[0]
old=node[2]; node[2]=old+' [W2-02]'
row0=bytearray(); R.encode_tree(tree,row0)
new_payload=R.rebuild_numbered_with_row0(payload,bytes(row0),q)
c2,e2=R.numbered_header(new_payload)
print('new len',len(new_payload),'count2',c2,'end2',e2,'orig end',end)
tree2,q2=R.parse_tree(ops,new_payload,R.HEADER_END+1,e2)
got=[n for n in tree2 if n[0]=='str'][0][2]
print('readback',repr(got))
