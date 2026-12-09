"""Read-only PE inspection for W5-19. Addresses are RVAs."""
from bisect import bisect_right
from collections import defaultdict
from pathlib import Path
import re
import struct
import sys

import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_64

ROOT = Path(__file__).resolve().parents[2]
BINARY = ROOT / 'bin' / 'game_plugin.dll'


class Image:
    def __init__(self):
        self.pe = pefile.PE(str(BINARY), fast_load=True)
        self.data = self.pe.__data__
        self.code = self.pe.sections[0]
        self.code_rva = self.code.VirtualAddress
        self.code_data = self.code.get_data()
        directory = self.pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
        self.functions = sorted((start, end, unwind) for start, end, unwind in struct.iter_unpack(
            '<III', self.pe.get_data(directory.VirtualAddress, directory.Size)
        ) if start and end > start)
        self.starts = [row[0] for row in self.functions]
        self.md = Cs(CS_ARCH_X86, CS_MODE_64)

    def owner(self, address):
        index = bisect_right(self.starts, address) - 1
        if index >= 0 and address < self.functions[index][1]:
            return self.functions[index][:2]
        return None

    def raw(self, address, size):
        return self.pe.get_data(address, size)

    def disassemble(self, address, size):
        return self.md.disasm(self.raw(address, size), address)

    def show(self, address, length=None):
        owner = self.owner(address)
        print(f'\n{address:#010x} owner {owner and tuple(hex(x) for x in owner)}')
        if length is None:
            address, end = owner or (address, address + 64)
            length = min(end - address, 0x5000)
        for ins in self.disassemble(address, length):
            print(f'{ins.address:08x} {ins.bytes.hex():22} {ins.mnemonic:9} {ins.op_str}')

    def xrefs(self, targets, calls=False):
        """Find candidates and retain only instructions decoded from a .pdata start."""
        if calls:
            pattern = re.compile(rb'[\xe8\xe9](?=.{4})', re.DOTALL)
        else:
            pattern = re.compile(rb'[\x48-\x4f]?[\x8d\x8b\x89\x3b\x39\x03\x01][\x05\x0d\x15\x1d\x25\x2d\x35\x3d](?=.{4})', re.DOTALL)
        candidates = defaultdict(list)
        for match in pattern.finditer(self.code_data):
            end = match.end() + 4
            target = self.code_rva + end + struct.unpack_from('<i', self.code_data, match.end())[0]
            if target in targets:
                address = self.code_rva + match.start()
                candidates[self.owner(address)].append((address, target))
        for owner, sites in candidates.items():
            if owner is None:
                for site, target in sites:
                    print(f'{target:08x} <- {site:08x} [no .pdata]')
                continue
            start, end = owner
            by_address = {ins.address: ins for ins in self.disassemble(start, end-start)}
            for site, target in sites:
                if site in by_address:
                    ins = by_address[site]
                    print(f'{target:08x} <- {site:08x} [{start:08x}] {ins.mnemonic} {ins.op_str}')

    def strings(self, terms):
        hits = set()
        for section in self.pe.sections:
            if section.Name.rstrip(b'\0') not in (b'.text', b'.rdata', b'.data', b'.sdata'):
                continue
            raw = section.get_data()
            for term in terms:
                for match in re.finditer(re.escape(term.encode()), raw, re.I):
                    start = raw.rfind(b'\0', max(0, match.start()-120), match.start()) + 1
                    end = raw.find(b'\0', match.end(), match.end()+160)
                    address = section.VirtualAddress + match.start()
                    literal_start = section.VirtualAddress + start
                    label = raw[start:end] if start and end != -1 else match.group()
                    if any(char < 32 or char > 126 for char in label):
                        label = match.group()
                        literal_start = address
                    print(f'{address:08x} {literal_start:08x} {label.decode("ascii")}')
                    hits.update((address, literal_start))
        return hits


def main():
    image = Image()
    mode, *args = sys.argv[1:]
    if mode in ('strings', 'stringrefs'):
        targets = image.strings(args)
        if mode == 'stringrefs':
            image.xrefs(targets)
    elif mode in ('xref', 'call'):
        image.xrefs({int(arg, 16) for arg in args}, calls=mode == 'call')
    elif mode == 'dis':
        for arg in args:
            parts = [int(part, 16) for part in arg.split(':')]
            image.show(*parts)
    elif mode == 'meta':
        for section in image.pe.sections:
            print(section.Name, hex(section.VirtualAddress), hex(section.Misc_VirtualSize), hex(section.PointerToRawData))
        print(len(image.functions), 'runtime functions')
    else:
        raise SystemExit(f'Unknown mode {mode}')


if __name__ == '__main__':
    main()
