"""Extract reproducible disassembly windows from known FM27 business routines."""
from bisect import bisect_right
from pathlib import Path
import argparse
import mmap
import struct

import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_64
from capstone.x86 import X86_OP_MEM, X86_REG_RIP

HERE = Path(__file__).resolve().parent
DLL = HERE.parents[1] / 'bin' / 'game_plugin.dll'
IMAGE_BASE = 0x180000000
ROUTINES = (0x2F1F1A0, 0x2F36F40, 0x2F36590, 0x2F379D0, 0x2F37C10,
            0x305E560, 0x305EE10, 0x38667C0, 0x3BBAD30, 0x3736FB0,
            0x11D7AC0, 0x11D8150, 0x16DB2A0)


class Image:
    def __init__(self):
        self.file = DLL.open('rb')
        self.data = mmap.mmap(self.file.fileno(), 0, access=mmap.ACCESS_READ)
        self.pe = pefile.PE(str(DLL), fast_load=True)
        if self.pe.OPTIONAL_HEADER.ImageBase != IMAGE_BASE:
            raise ValueError('Unexpected image base')
        directory = self.pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
        # The PE exception directory is standard Windows unwind metadata.
        records = self.read(directory.VirtualAddress, directory.Size, (b'.xcode',))
        self.functions = sorted((b, e) for b, e, _ in struct.iter_unpack('<III', records)
                                if b and e > b)
        self.starts = [begin for begin, _ in self.functions]
        self.decoder = Cs(CS_ARCH_X86, CS_MODE_64)
        self.decoder.detail = True

    def read(self, rva, size, names=(b'.xtext', b'.text', b'.xdata', b'.sdata', b'.sxdata')):
        section = self.pe.get_section_by_rva(rva)
        if section is None or section.Name.rstrip(b'\0') not in names:
            raise ValueError(f'RVA {rva:#x} outside allowed sections')
        offset = rva - section.VirtualAddress
        if offset < 0 or offset + size > min(section.SizeOfRawData, section.Misc_VirtualSize):
            raise ValueError(f'RVA range {rva:#x}+{size:#x} not file-backed')
        start = section.PointerToRawData + offset
        return self.data[start:start + size]

    def bounds(self, rva):
        index = bisect_right(self.starts, rva) - 1
        if index >= 0 and rva < self.functions[index][1]:
            return self.functions[index]
        return None

    def disassemble(self, begin, end):
        return self.decoder.disasm(self.read(begin, end - begin, (b'.xtext',)), begin)

    def line(self, ins):
        annotation = ''
        for op in ins.operands:
            if op.type == X86_OP_MEM and op.mem.base == X86_REG_RIP:
                target = ins.address + ins.size + op.mem.disp
                annotation = f' ; {target:#x}'
                try:
                    data = self.read(target, 4, (b'.text', b'.sdata'))
                except ValueError:
                    continue
                annotation += f' f32={struct.unpack("<f", data)[0]:.9g} u32={int.from_bytes(data, "little"):#x}'
        return f'{ins.address:08x}  {ins.bytes.hex():<22s} {ins.mnemonic:<8s} {ins.op_str}{annotation}'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rva', nargs='*', type=lambda s: int(s, 16))
    args = parser.parse_args()
    image = Image()
    output = HERE / 'out'
    output.mkdir(exist_ok=True)
    for rva in args.rva or ROUTINES:
        bounds = image.bounds(rva)
        if bounds is None:
            print(f'{rva:#x} has no unwind extent')
            continue
        begin, end = bounds
        if end - begin > 0x10000:
            raise ValueError(f'Unexpected function extent {bounds}')
        instructions = list(image.disassemble(begin, end))
        if not instructions or instructions[-1].address + instructions[-1].size != end:
            raise ValueError(f'Incomplete decode at {rva:#x}')
        (output / f'{begin:08x}.asm').write_text('\n'.join(map(image.line, instructions)) + '\n', encoding='utf-8')
        print(f'{begin:#010x}..{end:#010x} {len(instructions)} instructions')


if __name__ == '__main__':
    main()
