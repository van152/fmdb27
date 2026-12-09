from pathlib import Path
import struct
p=Path(r'<steam-lib>/steamapps/common/Football Manager 27\fm_Data\globalgamemanagers.assets')
d=p.read_bytes()
o=20
end=d.index(b'\x00',o); print('unity',d[o:end]); o=end+1
print('platform',struct.unpack_from('<i',d,o)[0]); o+=4
ett=d[o]; print('ett',ett); o+=1
tc=struct.unpack_from('<i',d,o)[0]; print('types',tc); o+=4
for i in range(min(tc,15)):
    s=o
    cls=struct.unpack_from('<i',d,o)[0];o+=4
    stripped=d[o];o+=1
    st=struct.unpack_from('<h',d,o)[0];o+=2
    h=d[o:o+16];o+=16
    print(i,'off',s,'class',cls,'strip',stripped,'script',st,'hash',h.hex())
print('after types offset',o)
print(d[o:o+128].hex(' '))
print('metadata size',struct.unpack_from('>I',d,0)[0],'file',struct.unpack_from('>I',d,4)[0],'dataoff',struct.unpack_from('>I',d,12)[0])
