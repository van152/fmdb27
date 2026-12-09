import sys,struct; sys.path.insert(0,'scripts')
import w2_02_roundtrip as R
from w2_01_grammar import PROGRAMS
arch, member, payload = R._load_numbered('server_db.dat', R.CLUB_TID)
count, end = R.numbered_header(payload)
flag = payload[R.HEADER_END]; ops = PROGRAMS[('server', R.CLUB_TID)][flag]
tree, q = R.parse_tree(ops, payload, R.HEADER_END + 1, end)
probe=bytearray(); R.encode_tree(tree,probe)
print('pre-mutation reencode identical', bytes(probe)==payload[R.HEADER_END+1:q])
strs=[n for n in tree if n[0]=='str']; node=strs[0]
print('str node off',node[4],'len',node[1],'val',repr(node[2]))
print('orig row0[36:48]',payload[R.HEADER_END+1+36:R.HEADER_END+1+48].hex(' '))
print('probe[36:48]   ',bytes(probe)[36:48].hex(' '))
node[2]=node[2]+' [W2-02]'
row0=bytearray(); R.encode_tree(tree,row0)
print('mut row0[36:56]',bytes(row0)[36:56].hex(' '))
print('row0 len',len(row0),'orig',q-(R.HEADER_END+1))
