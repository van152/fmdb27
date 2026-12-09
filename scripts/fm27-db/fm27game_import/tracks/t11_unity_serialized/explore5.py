import struct
from pathlib import Path
p=Path(r'<steam-lib>/steamapps/common/Football Manager 27\fm_Data\globalgamemanagers.assets')
d=p.read_bytes()
o=48
s=d.index(b'\x00',o);print('unity',d[o:s], 'offset',o);o=s+1
print('platform le/be',struct.unpack_from('<i',d,o)[0],struct.unpack_from('>i',d,o)[0]);o+=4
print('ett',d[o]);o+=1
tc=struct.unpack_from('<i',d,o)[0]; print('types LE',tc);o+=4
for i in range(min(tc,10)):
 st=o;cls=struct.unpack_from('<i',d,o)[0];o+=4
 stripped=d[o];o+=1
 si=struct.unpack_from('<h',d,o)[0];o+=2
 h=d[o:o+16];o+=16
 print(i,'off',st,'class',cls,'strip',stripped,'script',si,'hash',h.hex())
print('after types',o,d[o:o+80].hex(' '))
PY