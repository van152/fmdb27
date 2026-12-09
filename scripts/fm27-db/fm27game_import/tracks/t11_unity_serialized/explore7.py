import struct
from pathlib import Path
p=Path('tracks/t11_unity_serialized/cab_sample.bin')
d=p.read_bytes()
o=76
o=d.index(b'\0',o)+1  # unity version ends
o+=4                  # target platform
ett=d[o];o+=1
tc=struct.unpack_from('<i',d,o)[0];o+=4
for t in range(tc):
    cls=struct.unpack_from('<i',d,o)[0];o+=4
    stripped=d[o];o+=1
    script=struct.unpack_from('<h',d,o)[0];o+=2
    oldhash=d[o:o+16];o+=16
    node_count=struct.unpack_from('<i',d,o)[0];o+=4
    str_bytes=struct.unpack_from('<i',d,o)[0];o+=4
    print(f'\nTYPE {t} class={cls} stripped={stripped} script={script} hash={oldhash.hex()} nodes={node_count} strbytes={str_bytes}')
    nodes=[]
    for n in range(node_count):
        s=o
        version=struct.unpack_from('<H',d,o)[0];o+=2
        level=d[o];o+=1
        flags=d[o];o+=1
        type_offset=struct.unpack_from('<I',d,o)[0];o+=4
        name_offset=struct.unpack_from('<I',d,o)[0];o+=4
        byte_size=struct.unpack_from('<i',d,o)[0];o+=4
        index=struct.unpack_from('<i',d,o)[0];o+=4
        meta_flag=struct.unpack_from('<i',d,o)[0];o+=4
        nodes.append(dict(version=version,level=level,flags=flags,type_offset=type_offset,name_offset=name_offset,byte_size=byte_size,index=index,meta_flag=meta_flag))
        if n<12: print(f' N{n} off={s} ver={version} lev={level} fl={flags} to={type_offset:x} no={name_offset:x} sz={byte_size} idx={index} mf={meta_flag:x}')
    strs=d[o:o+str_bytes];o+=str_bytes
    def cstr(off):
        if off==0xffffffff: return None
        return strs[off:strs.index(b'\0',off)].decode('utf8')
    print(' string table:',repr(strs[:200]))
    print(' first nodes:',[(cstr(n['type_offset']),cstr(n['name_offset'])) for n in nodes[:12]])
print('\nAFTER TYPES offset',o, d[o:o+120].hex(' '))
# Try object count and objects
for count_at in [o,o+4,o+8,o+12,o+16]:
    cnt=struct.unpack_from('<i',d,count_at)[0]
    print('count at',count_at,cnt)
