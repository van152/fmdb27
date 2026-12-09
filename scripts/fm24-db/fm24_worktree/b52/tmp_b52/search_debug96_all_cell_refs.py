from pathlib import Path
import struct
import pefile
raw=Path('input/editor.exe').read_bytes();pe=pefile.PE(data=raw,fast_load=True);base=pe.OPTIONAL_HEADER.ImageBase
for label,values,fmt in (
    ('qword_va',[0x1417D6DD0+i*8 for i in range(96)],'<Q'),
    ('dword_rva',[0x1417D6DD0-base+i*8 for i in range(96)],'<I')):
    all_hits=[]
    for i,value in enumerate(values):
        needle=struct.pack(fmt,value);pos=0
        while (pos:=raw.find(needle,pos))>=0:
            all_hits.append((i,hex(value),hex(pos)));pos+=1
    print(label,'values',len(values),'total_hits',len(all_hits),'samples',all_hits[:30])
