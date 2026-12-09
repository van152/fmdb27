import sys,struct; sys.path.insert(0,'scripts')
import w2_02_roundtrip as R
from w2_01_grammar import PROGRAMS
import w2_02_containers as C
arch, member, payload = R._load_numbered("server_db.dat", R.CLUB_TID)
count, end = R.numbered_header(payload)
flag = payload[R.HEADER_END]; ops = PROGRAMS[("server", R.CLUB_TID)][flag]
tree, q = R.parse_tree(ops, payload, R.HEADER_END + 1, end)
strs=[n for n in tree if n[0]=='str']; strs[0][2]=strs[0][2]+' [W2-02]'
row0=bytearray(); R.encode_tree(tree,row0)
new_payload=R.rebuild_numbered_with_row0(payload,bytes(row0),q)
c2,e2=R.numbered_header(new_payload)
print('new len',len(new_payload),'count',c2,'end2',e2,'orig end',end,'delta',len(new_payload)-len(payload))
print('newp[40:60]',new_payload[40:60].hex(' '))
print('orig[40:60]',payload[40:60].hex(' '))
# now build and re-parse the member payload from the rebuilt archive
rebuilt_file, stats = arch.build({member["path"]: new_payload}, copy_original_frames=True)
print('archive len',len(rebuilt_file),'orig',len(arch.raw))
new_arch=C.FmfArchive(rebuilt_file,'server_patched')
nm=next(m for m in new_arch.members if m['path']==member['path'])
back=new_arch.member_payload(nm)
print('member back len',len(back),'expected',len(new_payload),'equal',back==new_payload)
print('back[40:60]',back[40:60].hex(' '))
c3,e3=R.numbered_header(back); print('back count',c3,'end3',e3)
