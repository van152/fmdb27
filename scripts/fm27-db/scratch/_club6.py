import sys,struct; sys.path.insert(0,'scripts')
import w2_02_roundtrip as R
from w2_01_grammar import PROGRAMS
import w2_02_containers as C
arch, member, payload = R._load_numbered('server_db.dat', R.CLUB_TID)
count, end = R.numbered_header(payload)
flag = payload[R.HEADER_END]; ops = PROGRAMS[('server', R.CLUB_TID)][flag]
tree, q = R.parse_tree(ops, payload, R.HEADER_END + 1, end)
strs=[n for n in tree if n[0]=='str']; strs[0][2]=strs[0][2]+' [W2-02]'
row0=bytearray(); R.encode_tree(tree,row0)
new_payload=R.rebuild_numbered_with_row0(payload,bytes(row0),q)
rb,stats=arch.build({member['path']: new_payload}, copy_original_frames=True)
d=struct.unpack_from('<Q',rb,21)[0]; b=struct.unpack_from('<Q',rb,29)[0]
print('data_rel',d,'base_rel',b,'=> toc',21+d,'filelen',len(rb))
print('total_packed',stats['total_packed'],'dirpacked',stats['dir_packed_bytes'])
print('21+d magic',rb[21+d:21+d+9].hex(' '))
