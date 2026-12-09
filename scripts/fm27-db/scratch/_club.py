import sys,struct; sys.path.insert(0,'scripts')
import w2_02_roundtrip as R
from w2_01_grammar import PROGRAMS
arch,member,payload=R._load_numbered('server_db.dat',3)
count,end=R.numbered_header(payload)
flag=payload[R.HEADER_END]; ops=PROGRAMS[('server',3)][flag]
tree,q=R.parse_tree(ops,payload,R.HEADER_END+1,end)
probe=bytearray(); R.encode_tree(tree,probe)
print('roundtrip identical:',bytes(probe)==payload[R.HEADER_END+1:q], 'q',q)
strs=[n for n in tree if n[0]=='str']
print('str nodes',[(n[4],n[1],n[2][:30]) for n in strs])
node=strs[0]; node[2]=node[2]+' [W2-02]'
row0=bytearray(); R.encode_tree(tree,row0)
print('new row0 len',len(row0),'old',q-(R.HEADER_END+1))
newp=R.rebuild_numbered_with_row0(payload,bytes(row0))
print('new payload len',len(newp),'orig',len(payload))
c2,e2=R.numbered_header(newp); print('new count',c2,'new end',e2, 'shift',e2-end)
tree2,q2=R.parse_tree(ops,newp,R.HEADER_END+1,e2)
got=[n for n in tree2 if n[0]=='str'][0][2]
print('readback name:',repr(got))
