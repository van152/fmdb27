from pathlib import Path
import struct
import pefile

path=Path('input/editor.exe')
raw=path.read_bytes()
pe=pefile.PE(data=raw, fast_load=True)
base=pe.OPTIONAL_HEADER.ImageBase
ranges={
 'debug96':[0x1417D6DC8,0x1417D6DD0,0x1417D7050,0x1417D70C8,0x1417D70D0],
 'debug762':[0x141943E38,0x141943E40,0x1419440C0,0x141945608,0x141945610],
}
sections=[]
for sec in pe.sections:
 start=sec.PointerToRawData;end=start+sec.SizeOfRawData
 sections.append((start,end,sec.Name.rstrip(b'\0').decode('ascii','replace')))
for label,vas in ranges.items():
 print('\n',label)
 for va in vas:
  rva=va-base;needle=struct.pack('<I',rva);hits=[];pos=0
  while (pos:=raw.find(needle,pos))>=0:
   sec=next((name for lo,hi,name in sections if lo<=pos<hi),'overlay')
   hits.append((hex(pos),sec));pos+=1
  print(hex(va),'rva',hex(rva),'hits',len(hits),hits[:30])
