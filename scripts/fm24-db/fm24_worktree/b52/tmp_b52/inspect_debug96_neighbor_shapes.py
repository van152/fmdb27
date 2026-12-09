import struct
from pathlib import Path
import capstone,pefile
root=Path(__file__).resolve().parents[1];raw=(root/'input/editor.exe').read_bytes();pe=pefile.PE(data=raw,fast_load=True);base=pe.OPTIONAL_HEADER.ImageBase
md=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64);md.detail=True
va_targets=[0x1404A5D70,0x1404A5DB0,0x1404A8060,0x1404A80B0,0x1404A80E0,0x1404A8180,0x1404A5E20,0x1404A5EC0,0x1404A5FE0,0x1404A5C40,0x1404A5C80]
for va in va_targets:
 off=pe.get_offset_from_rva(va-base);buf=raw[off:off+128]
 ins=[]
 for i in md.disasm(buf,va):
  ins.append(f'{i.address:#x}: {i.bytes.hex():<20} {i.mnemonic} {i.op_str}')
  if i.mnemonic in ('ret','retf','int3','jmp') or len(ins)>=20:break
 print('\nTARGET',hex(va),'section',next((s.Name.rstrip(b'\\0').decode(errors='replace') for s in pe.sections if s.VirtualAddress<=va-base<s.VirtualAddress+max(s.Misc_VirtualSize,s.SizeOfRawData)),'none'))
 print('\n'.join(ins))
