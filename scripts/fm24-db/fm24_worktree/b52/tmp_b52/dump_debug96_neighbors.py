from pathlib import Path
import struct
import pefile
raw=Path('input/editor.exe').read_bytes();pe=pefile.PE(data=raw,fast_load=True);base=pe.OPTIONAL_HEADER.ImageBase
for lo,hi in [(0x1417D6D00,0x1417D6DD0),(0x1417D6DD0,0x1417D70D0),(0x1417D70D0,0x1417D7200)]:
 print('\nRANGE',hex(lo),hex(hi))
 for va in range(lo,hi,8):
  off=pe.get_offset_from_rva(va-base);val=struct.unpack_from('<Q',raw,off)[0]
  print(hex(va),hex(val), 'rva='+hex(val-base) if base<=val<base+0x3000000 else '')
