import re
from pathlib import Path
p=Path('<fm27game>/tracks/t11_unity_serialized/cab_sample.bin')
d=p.read_bytes()
# string table likely at 1963..2205; string offsets are relative to END of buffer (2205).
strs=d[1963:2205]
def cstr(off):
 if off&0x80000000: off=len(strs)-(off&0x7fffffff)
 if off<0 or off>=len(strs): return None
 e=strs.find(b'\0',off)
 return strs[off:e].decode('utf8','replace')
import struct
for i in range(58):
 q=107+i*32
 v,l,fl=struct.unpack_from('<HBB',d,q)
 to,no,bs,idx,mf=struct.unpack_from('<IIiiI',d,q+4)
 print(i,'ver',v,'lev',l,'fl',fl,'type',cstr(to),'name',cstr(no),'bs',bs,'idx',idx,'mf',hex(mf))
PY