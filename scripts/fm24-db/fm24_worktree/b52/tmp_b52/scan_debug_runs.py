import pefile,struct
from pathlib import Path
p=pefile.PE('input/editor.exe',fast_load=True)
d=Path('input/editor.exe').read_bytes();base=p.OPTIONAL_HEADER.ImageBase
execs=[]
for s in p.sections:
 if s.Characteristics&0x20000000:
  execs.append((base+s.VirtualAddress,base+s.VirtualAddress+max(s.Misc_VirtualSize,s.SizeOfRawData),s.Name.rstrip(b'\0').decode()))
print('execs',[(hex(a),hex(b),n) for a,b,n in execs])
for s in p.sections:
 if s.Name.rstrip(b'\0')!=b'.debug':continue
 st=base+s.VirtualAddress;off=s.PointerToRawData;size=s.SizeOfRawData;buf=d[off:off+size]
 runs=[];r=[]
 for i in range(0,len(buf)-7,8):
  val=struct.unpack_from('<Q',buf,i)[0];target=next((n for a,b,n in execs if a<=val<b),None)
  if target:r.append((st+i,val,target))
  else:
   if len(r)>=8:runs.append(r)
   r=[]
 if len(r)>=8:runs.append(r)
 print('section',hex(st),hex(size),'runs',len(runs),'long>=81',sum(len(x)>=81 for x in runs))
 for r in sorted(runs,key=len,reverse=True)[:150]:
  print(hex(r[0][0]),len(r),r[0][2],'slot80',hex(r[80][1]) if len(r)>80 else '-', 'last',hex(r[-1][1]))
