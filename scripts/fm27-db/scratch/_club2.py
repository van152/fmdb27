import sys,struct; sys.path.insert(0,'scripts')
import w2_02_roundtrip as R
from w2_01_grammar import PROGRAMS
arch,member,payload=R._load_numbered('server_db.dat',3)
count,end=R.numbered_header(payload)
flag=payload[R.HEADER_END]; ops=PROGRAMS[('server',3)][flag]
tree,q=R.parse_tree(ops,payload,R.HEADER_END+1,end)
strs=[n for n in tree if n[0]=='str']; strs[0][2]=strs[0][2]+' [W2-02]'
row0=bytearray(); R.encode_tree(tree,row0)
newp=R.rebuild_numbered_with_row0(payload,bytes(row0),q)
print('lens',len(payload),len(newp),'delta',len(newp)-len(payload))
c2,e2=R.numbered_header(newp); print('count',c2,'end',e2,'orig end',end)
# compare tails
print('orig tail',payload[end-8:end+8].hex(' '))
print('new  tail',newp[e2-8:e2+8].hex(' '))
