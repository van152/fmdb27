import sys,struct; sys.path.insert(0,'scripts')
import w2_02_roundtrip as R
from w2_01_grammar import PROGRAMS
arch,member,payload=R._load_numbered('server_db.dat',3)
c,e=R.numbered_header(payload)
fl=payload[R.HEADER_END]; ops=PROGRAMS[('server',3)][fl]
tr,q=R.parse_tree(ops,payload,R.HEADER_END+1,e)
def flat(ns,out):
    for n in ns:
        out.append(n)
        if n[3]: flat(n[3],out)
nodes=[]; flat(tr,nodes)
print('q',q,'expected end 195; header_end',R.HEADER_END)
print('num vec nodes at offset 130-175:')
for n in nodes:
    if n[0]=='vec' and 130<=n[4]<=175: print('  vec off',n[4],'w',n[1],'count',n[2],'nkids',len(n[3]))
print('ops tail:')
print(ops[14:])
