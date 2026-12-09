from pathlib import Path
import struct
import pefile

raw=Path('input/editor.exe').read_bytes()
pe=pefile.PE(data=raw,fast_load=False)
base=pe.OPTIONAL_HEADER.ImageBase
sections=[]
for s in pe.sections:
 sections.append((s.PointerToRawData,s.PointerToRawData+s.SizeOfRawData,s.VirtualAddress,s.Misc_VirtualSize,s.Name.rstrip(b'\0').decode('ascii','replace')))
runtime=[]
for item in getattr(pe,'DIRECTORY_ENTRY_EXCEPTION',[]):
 row=item.struct
 runtime.append((base+row.BeginAddress,base+row.EndAddress))
def owner(va):return next(((hex(a),hex(b)) for a,b in runtime if a<=va<b),None)
for code in ('msn2','sbs2','ntm2'):
 value=int.from_bytes(code.encode('ascii'),'big'); needle=struct.pack('<I',value);pos=0;hits=[]
 while (pos:=raw.find(needle,pos))>=0:
  sec=next((s for s in sections if s[0]<=pos<s[1]),None)
  if sec:
   va=base+sec[2]+(pos-sec[0])
   hits.append((hex(va),sec[4],owner(va)))
  else:hits.append((hex(pos),'overlay',None))
  pos+=1
 print(code,hex(value),'little_endian_bytes',needle.hex(),'hits',len(hits))
 for hit in hits:print(' ',hit)
