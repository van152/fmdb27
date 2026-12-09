import struct
from pathlib import Path
p=Path(r'<steam-lib>/steamapps/common/Football Manager 27\fm_Data\globalgamemanagers.assets')
d=p.read_bytes()
start=1226; end=147356
best=[]
for q in range(start,end-8):
    n=struct.unpack_from('<i',d,q)[0]
    if not (0<n<5000): continue
    ok=0
    pos=q+4
    prev=-1
    for j in range(min(n,20)):
        if pos+24>end: break
        pid=struct.unpack_from('<q',d,pos)[0]
        bs, bsz, tid = struct.unpack_from('<IIi',d,pos+8)
        pos+=20
        if 0<pid<10**9 and 0<=bs<len(d) and 0<bsz<10**7 and -2<=tid<100:
            ok+=1
        else: break
    if ok>=15:
        best.append((q,n,ok))
print('candidates',best[:20])
for q,n,ok in best[:3]:
    print('at',q,'n',n,d[q:q+4+20*8].hex(' '))
PY