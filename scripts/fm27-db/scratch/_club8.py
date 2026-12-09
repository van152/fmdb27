import sys,struct; sys.path.insert(0,'scripts')
import w2_02_roundtrip as R
from w2_01_grammar import PROGRAMS
arch, member, payload = R._load_numbered('server_db.dat', R.CLUB_TID)
count, end = R.numbered_header(payload)
flag = payload[R.HEADER_END]; ops = PROGRAMS[('server', R.CLUB_TID)][flag]
tree, q = R.parse_tree(ops, payload, R.HEADER_END + 1, end)
strs=[n for n in tree if n[0]=='str']; node=strs[0]
old=node[2]; node[2]=old+' [W2-02]'
row0=bytearray(); R.encode_tree(tree,row0)
new_payload=R.rebuild_numbered_with_row0(payload,bytes(row0),q)
count2,end2=R.numbered_header(new_payload)
# parse row0 only: use the whole remaining body as bound
try:
    tree2,q2=R.parse_tree(ops,new_payload,R.HEADER_END+1,end2)
    print('parsed q2',q2,'end2',end2)
except Exception as e:
    print('full parse failed:',e)
# parse with bound = just past expected row0 end (q + delta)
delta=len(row0)-(q-(R.HEADER_END+1))
print('delta',delta,'expected row0 end',q+delta)
tree2,q2=R.parse_tree(ops,new_payload,R.HEADER_END+1,q+delta)
print('row0 parsed to',q2,'str0',[n[2] for n in tree2 if n[0]=='str'][0])
