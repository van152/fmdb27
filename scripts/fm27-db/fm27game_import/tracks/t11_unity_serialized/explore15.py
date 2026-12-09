import struct
from pathlib import Path
d=Path('tracks/t11_unity_serialized/cab_sample.bin').read_bytes()
# Known first type header at 76 class 142, hash 16 bytes, nodeCount at 99, strBytes at 103, tree nodes from 107?
# Try node size 24 but maybe first 20 bytes are: version u16, level u8, flags u8, typeOff u32, nameOff u32, byteSize i32, index i32 =20 and metaFlag is 4 bytes LATER? 
# Let's see pattern from Unity docs: TypeTreeNode fields: u16 version; u8 level; u8 flags; u32 type_str_offset; u32 name_str_offset; i32 byte_size; i32 index; i32 meta_flag; (v22 maybe u64 ref?) 
# Our node at 107: 03 00 00 00 00 00 00 00 37 00 00 80 ff ff ff ff 00 00 00 00 00 80 00 00 (24 bytes) => ver3,lev0,flags0,typeOff=0,nameOff=0x80000037,size=-1,index=0,meta=0x8000. Then next 8 bytes 00 00 00 00 00 00 00 00 (maybe ref?) actually node 2 starts at 131 with 00 00 00 00 00 00 00 00 01 00 01 00 48 03 00 80 ... doesn't fit version=0.
# Try node size=32 with last 8 zero. node2 at 139 fits.
# First type ends 1963+242=2205.
# Examine bytes at 2205 onward: 00 00 00 00 | 72 00 00 00 00 00 00 e4 | ...
# Could be object count 0, then object PathID 0xe400000000000072? no PathID 0x72000000...?
# Let's search for Type 1 header near 2205 with class 115 (0x73) preceded by nothing: at 2203 bytes "73 00 00 00 00 00 72 00..." 
# Actually 2205 zero then 2209 0x72 not 0x73. But strings at 2203 end "...Hashes\0" -> 0x73 is 's' not class!
print('type1 candidate at 2205 is object table, not type! But header says 2 types.')
# Maybe typecount is at 72 value 2, but type1 stripped etc actually starts 2209 with class 114? Let's scan plausible type header: class 115 preceded by stripped 0 script -1 hash. Search for 73 00 00 00 00 ff ff
for i in range(1900,2500):
 if d[i:i+8]==b'\x73\x00\x00\x00\x00\xff\xff': print('candidate',i,d[i:i+30].hex(' '))
# Maybe Type1 starts at 2205 with class=0? If enable_type_tree=1, type info may have 2 types: class 142 and class 115; 115 not found as e.g. long. But object typeIndex? find small object records
for needle in [b'\x8e\x00\x00\x00\x00\xff\xff',b'\x73\x00\x00\x00\x00\xff\xff',b'\x72\x00\x00\x00\x00\x00']:
 p=0
 while True:
  p=d.find(needle,p)
  if p<0:break
  print(needle[:4].hex(),'at',p);p+=1
