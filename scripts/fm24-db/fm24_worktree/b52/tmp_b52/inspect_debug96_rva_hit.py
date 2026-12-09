from pathlib import Path
import struct
import pefile
import capstone
raw=Path('input/editor.exe').read_bytes();pe=pefile.PE(data=raw,fast_load=False);base=pe.OPTIONAL_HEADER.ImageBase
fo=0x293c628
sec=next((s for s in pe.sections if s.PointerToRawData<=fo<s.PointerToRawData+s.SizeOfRawData),None)
print('file_offset',hex(fo),'section',sec.Name.rstrip(b'\0').decode(),hex(sec.Characteristics))
va=base+sec.VirtualAddress+(fo-sec.PointerToRawData)
print('va',hex(va),'bytes',raw[fo-24:fo+32].hex())
needle=struct.pack('<I',0x17d7088)
print('hit_offset_inside_instruction',hex(fo))
md=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64);md.detail=True;md.skipdata=True
start=va-16;off=fo-16
for insn in md.disasm(raw[off:off+64],start):print(hex(insn.address),insn.bytes.hex(),insn.mnemonic,insn.op_str)
for entry in getattr(pe,'DIRECTORY_ENTRY_EXCEPTION',[]):
 if base+entry.struct.BeginAddress<=va<base+entry.struct.EndAddress:print('runtime_owner',hex(base+entry.struct.BeginAddress),hex(base+entry.struct.EndAddress))
