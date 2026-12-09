from pathlib import Path
import pefile
import capstone
from capstone.x86 import X86_OP_IMM
raw=Path('input/editor.exe').read_bytes();pe=pefile.PE(data=raw,fast_load=True);base=pe.OPTIONAL_HEADER.ImageBase
md=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64);md.detail=True
fields={'msn2':0x6d736e32,'sbs2':0x73627332,'ntm2':0x6e746d32}
ranges={'sub_140D3E5E0':(0x140d3e5e0,0x140d40c3c),'sub_1409208F0':(0x1409208f0,0x1409234c5),'sub_140AD8010':(0x140ad8010,0x140adc7d0)}
for name,(start,end) in ranges.items():
 print('\n',name)
 code=pe.get_data(start-base,end-start)
 for insn in md.disasm(code,start):
  imms=[op.imm&0xffffffff for op in insn.operands if op.type==X86_OP_IMM]
  keys=[key for key,val in fields.items() if val in imms]
  if keys: print(hex(insn.address),insn.mnemonic,insn.op_str,'bytes',insn.bytes.hex(),'keys',keys)
