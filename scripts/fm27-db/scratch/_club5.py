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
ntoc=21+struct.unpack_from('<Q',rb,21)[0]; nbase=21+struct.unpack_from('<Q',rb,29)[0]
print('new base',nbase,'toc',ntoc,'filelen',len(rb))
print('toc magic',rb[ntoc:ntoc+9].hex(' '),'expected',C.FMF_MAGIC.hex())
print('last 16',rb[-16:].hex(' '),'dirframe len',len(rb)-(ntoc+9))
print('stats', {k:v for k,v in stats.items() if k!='frames'})
na=C.FmfArchive(rb,'patched')
nm=next(m for m in na.members if m['path']==member['path'])
back=na.member_payload(nm)
print('member back==new_payload', back==new_payload, len(back), len(new_payload))
others=all(__import__('hashlib').sha256(na.member_payload(m)).hexdigest()==__import__('hashlib').sha256(arch.member_payload(o)).hexdigest() for o,m in zip(arch.members,na.members) if o['path']!=member['path'])
print('others unchanged',others)
