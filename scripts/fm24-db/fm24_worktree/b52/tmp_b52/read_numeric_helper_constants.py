import struct
import pefile
p=pefile.PE('input/editor.exe')
base=p.OPTIONAL_HEADER.ImageBase
raw=p.__data__
for va in (0x1417597f0,0x141770840):
    offset=p.get_offset_from_rva(va-base)
    qword=struct.unpack_from('<Q',raw,offset)[0]
    print(hex(va),'offset',hex(offset),'qword',hex(qword),'float',struct.unpack_from('<f',raw,offset)[0])
