"""Offline PE inspection for W5-20. Run with py -3.14 -B."""
import argparse
from bisect import bisect_right
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import struct

import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_64
from capstone.x86 import X86_OP_IMM, X86_OP_MEM, X86_REG_RIP

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
DLL = ROOT / 'bin/game_plugin.dll'


class Image:
    def __init__(self):
        self.pe = pefile.PE(str(DLL), fast_load=True)
        self.base = self.pe.OPTIONAL_HEADER.ImageBase
        self.data = self.pe.sections[0].get_data()
        self.start = self.pe.sections[0].VirtualAddress
        directory = self.pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
        self.functions = list(struct.iter_unpack('<III', self.read(directory.VirtualAddress, directory.Size)))
        self.starts = [row[0] for row in self.functions]
        self.cs = Cs(CS_ARCH_X86, CS_MODE_64)
        self.cs.detail = True

    def read(self, address, size):
        data = self.pe.get_data(address, size)
        if len(data) != size:
            raise ValueError(f'incomplete PE read at {address:#x}')
        return data

    def fn(self, address):
        index = bisect_right(self.starts, address) - 1
        if index >= 0:
            start, stop, _ = self.functions[index]
            if start <= address < stop:
                return start, stop
        return None

    def dis(self, start, stop):
        return self.cs.disasm(self.read(start, stop - start), start)

    def ins(self, address):
        return next(self.dis(address, address + 15))

    def text(self, address, length=120):
        try:
            return self.read(address, length).split(b'\x00', 1)[0].decode('ascii')
        except (UnicodeError, pefile.PEFormatError, ValueError):
            return ''

    def show(self, start, stop):
        for ins in self.dis(start, stop):
            annotation = []
            for op in ins.operands:
                if op.type == X86_OP_MEM and op.mem.base == X86_REG_RIP:
                    address = ins.address + ins.size + op.mem.disp
                    name = self.text(address)
                    if len(name) >= 4 and name.isprintable():
                        annotation.append(name)
                    elif ins.mnemonic in ('mulss', 'divss', 'movss', 'addss', 'subss', 'comiss', 'ucomiss', 'minss', 'maxss'):
                        annotation.append(f'{address:x} f32={struct.unpack("<f",self.read(address,4))[0]:g}')
            extra = ' ; ' + ', '.join(annotation) if annotation else ''
            print(f'{ins.address:08x} {ins.bytes.hex():22} {ins.mnemonic:10} {ins.op_str}{extra}')

    def relative_refs(self, targets, rip):
        # Find disp32 candidates with a vectorized pass. Each candidate must
        # decode as the required instruction on a runtime-function boundary path.
        import numpy as np

        func_addresses = set()
        code = self.data
        points = np.array(sorted(targets), dtype=np.int32)
        for offset in range(4):
            limit = len(code) - ((len(code) - offset) % 4)
            disp = np.frombuffer(code, dtype='<i4', count=(limit - offset) // 4, offset=offset)
            dest = disp + np.arange(self.start + offset + 4, self.start + limit + 1, 4, dtype=np.int32)
            indices = np.nonzero(np.isin(dest, points, kind='table'))[0]
            for index in indices:
                pos = int(index) * 4 + offset
                end = self.start + pos + 4
                if rip:
                    candidates = (end - n for n in range(5, 9))
                elif pos and code[pos - 1] in (0xe8, 0xe9):
                    candidates = (end - 5,)
                else:
                    continue
                for address in candidates:
                    ins = self.ins(address) if code[address - self.start] in (0x48, 0x4c, 0x49, 0x4d, 0xe8, 0xe9, 0x8d, 0x8b) else None
                    if ins is None or ins.address + ins.size != end:
                        continue
                    valid = (any(op.type == X86_OP_MEM and op.mem.base == X86_REG_RIP for op in ins.operands) if rip
                             else ins.mnemonic in ('call', 'jmp') and ins.operands[0].type == X86_OP_IMM)
                    if valid:
                        fn = self.fn(address)
                        if fn:
                            func_addresses.add(fn)
        for start, stop in sorted(func_addresses):
            for ins in self.dis(start, stop):
                for op in ins.operands:
                    if rip and op.type == X86_OP_MEM and op.mem.base == X86_REG_RIP:
                        destination = ins.address + ins.size + op.mem.disp
                    elif not rip and ins.mnemonic in ('call', 'jmp') and op.type == X86_OP_IMM:
                        destination = op.imm
                    else:
                        continue
                    if destination in targets:
                        yield ins.address, destination, start, stop

    def named(self, expression):
        patterns = re.compile(expression, re.I)
        for section in self.pe.sections[1:4]:
            data = section.get_data()
            for match in re.finditer(rb'[ -~]{5,}\x00', data):
                name = match.group()[:-1].decode('ascii')
                if patterns.search(name):
                    yield section.VirtualAddress + match.start(), name

    def vtables(self, expression):
        for address, name in self.named(expression):
            if not name.startswith('.?AV'):
                continue
            td = address - 16
            for section in self.pe.sections[1:4]:
                data = section.get_data()
                for match in re.finditer(re.escape(struct.pack('<I', td)), data):
                    offset = match.start() - 12
                    if offset < 0 or offset + 24 > len(data):
                        continue
                    col = section.VirtualAddress + offset
                    sig, thisoff, _, _, _, self_rva = struct.unpack_from('<6I', data, offset)
                    if sig != 1 or self_rva != col:
                        continue
                    vals = struct.pack('<Q', self.base + col)
                    for vt_match in re.finditer(re.escape(vals), data):
                        vt = section.VirtualAddress + vt_match.end()
                        slots = []
                        for (va,) in struct.iter_unpack('<Q', self.read(vt, 0x180)):
                            fn = va - self.base
                            if not self.start <= fn < self.start + len(self.data):
                                break
                            slots.append(fn)
                        if slots:
                            yield name, thisoff, vt, slots

    def candidate_writes(self):
        # Word store or direct arithmetic with offsets common to the hybrid staff layout.
        spec = rb'\x66[\x40-\x4f]?(?:\x89|\xc7|\x01|\x29|\x83|\xff)[\x80-\xbf][\xd4\xd6\xd8]\x00\x00\x00'
        groups = defaultdict(list)
        for match in re.finditer(spec, self.data):
            address = self.start + match.start()
            fn = self.fn(address)
            if fn:
                groups[fn].append(address)
        for (start, stop), candidates in groups.items():
            sites = set(candidates)
            writes = []
            for ins in self.dis(start, stop):
                if ins.address not in sites:
                    continue
                op = ins.operands[0]
                if op.type == X86_OP_MEM and op.size == 2 and op.mem.base != X86_REG_RIP and op.mem.disp in (0xd4, 0xd6, 0xd8):
                    writes.append((ins.address, ins.mnemonic, ins.op_str, op.mem.disp))
            if writes:
                yield start, stop, writes


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=('show', 'fn', 'refs', 'names', 'vtables', 'writes', 'hash'))
    parser.add_argument('args', nargs='*')
    opts = parser.parse_args()
    image = Image()
    if opts.mode == 'hash':
        with DLL.open('rb') as source:
            print(hashlib.file_digest(source, 'sha256').hexdigest())
    elif opts.mode == 'show':
        image.show(*(int(arg, 16) for arg in opts.args))
    elif opts.mode == 'fn':
        for arg in opts.args:
            fn = image.fn(int(arg, 16))
            if fn:
                print(f'--- {fn[0]:x} {fn[1]:x}')
                image.show(*fn)
    elif opts.mode == 'names':
        for address, name in image.named(opts.args[0]):
            print(f'{address:x} {name}')
    elif opts.mode == 'vtables':
        for name, thisoff, vt, slots in image.vtables(opts.args[0]):
            print(name, hex(thisoff), hex(vt), ' '.join(f'{i*8:x}:{x:x}' for i, x in enumerate(slots)))
    elif opts.mode == 'writes':
        for start, stop, writes in image.candidate_writes():
            print(f'{start:x} {stop:x}', '; '.join(f'{a:x} {m} {o}' for a, m, o, _ in writes))
    else:
        rp = opts.args[0] == 'rip'
        print(json.dumps(list(image.relative_refs({int(arg, 16) for arg in opts.args[1:]}, rp))))


if __name__ == '__main__':
    main()
