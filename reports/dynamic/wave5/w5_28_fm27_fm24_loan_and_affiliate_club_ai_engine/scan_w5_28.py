"""Explore simulation RTTI, code references and instruction windows in the local PE files."""
from bisect import bisect_right
from collections import defaultdict
import argparse
import hashlib
import json
import re
import struct
from pathlib import Path

from capstone import Cs, CS_ARCH_X86, CS_MODE_64
from capstone.x86_const import X86_OP_IMM, X86_OP_MEM, X86_REG_RIP

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
CONFIG = {
    24: ('bin/fm24/fm.exe', '.sdata', '.idata', '.xtls'),
    27: ('bin/game_plugin.dll', '.xtext', '.text', '.xdata'),
}
DECODER = Cs(CS_ARCH_X86, CS_MODE_64)
DECODER.detail = True
TOKENS = re.compile(rb'loan[_ ]?(offer|recall|contract|fee|manager|playing|wage|option|promise|negotiat)|loan.{0,26}(buy|monthly|mandatory)|loan.{0,60}(not playing|playing time|wage percentage)|affiliate|feeder.club|club.link|takeover|sugar.daddy|transfer.embargo|enjoying.life|looking.to.leave|willing.to.listen', re.I)


def find_all(data, pattern):
    pos = data.find(pattern)
    while pos != -1:
        yield pos
        pos = data.find(pattern, pos + 1)


class Image:
    def __init__(self, version):
        self.version = version
        self.name, code, data, types = CONFIG[version]
        self.path = ROOT / self.name
        self.sections = {}
        self.info = {}
        self.size = self.path.stat().st_size
        with self.path.open('rb') as stream:
            dos = stream.read(64)
            assert dos[:2] == b'MZ'
            stream.seek(struct.unpack_from('<I', dos, 60)[0])
            header = stream.read(24)
            assert header[:4] == b'PE\0\0'
            n = struct.unpack_from('<H', header, 6)[0]
            self.timestamp = struct.unpack_from('<I', header, 8)[0]
            optional = stream.read(struct.unpack_from('<H', header, 20)[0])
            assert struct.unpack_from('<H', optional)[0] == 0x20b
            self.base = struct.unpack_from('<Q', optional, 24)[0]
            self.image_size = struct.unpack_from('<I', optional, 56)[0]
            exception, length = struct.unpack_from('<II', optional, 136)
            entries = stream.read(n * 40)
            for entry in range(0, len(entries), 40):
                name = entries[entry:entry + 8].rstrip(b'\0').decode('ascii')
                if name not in (code, data, types, '.xcode'):
                    continue
                virtual, va, raw, pos = struct.unpack_from('<4I', entries, entry + 8)
                if name == '.xcode':
                    assert va <= exception and exception + length <= va + raw and length % 12 == 0
                    stream.seek(pos + exception - va)
                    table = stream.read(length)
                    assert len(table) == length
                    self.info[name] = (exception, pos + exception - va, length, table)
                    continue
                size = min(virtual, raw)
                stream.seek(pos)
                contents = stream.read(size)
                assert len(contents) == size
                self.sections[name] = (va, contents)
                self.info[name] = (va, pos, size, contents)
        self.codeva, self.code = self.sections[code]
        self.datava, self.data = self.sections[data]
        self.typeva, self.types = self.sections[types]
        self.functions = {a: b for a, b, _ in struct.iter_unpack('<III', table)
                          if self.codeva <= a < b <= self.codeva + len(self.code)}
        self.starts = sorted(self.functions)

    def binary_record(self):
        return {'path': self.name, 'size': self.size, 'image_base': hex(self.base),
                'timestamp': hex(self.timestamp), 'image_size': hex(self.image_size),
                'read_ranges': {name: {'rva': hex(rva), 'offset': hex(offset), 'size': size,
                                       'sha256': hashlib.sha256(contents).hexdigest()}
                                for name, (rva, offset, size, contents) in self.info.items()}}

    def get(self, rva, size):
        for va, data in self.sections.values():
            if va <= rva and rva + size <= va + len(data):
                return data[rva - va:rva - va + size]
        raise ValueError(f'Unmapped RVA {rva:#x} ({size:#x} bytes)')

    def entry(self, rva):
        i = bisect_right(self.starts, rva) - 1
        if i >= 0 and rva < self.functions[self.starts[i]]:
            return self.starts[i]
        return None

    def instructions(self, start, end):
        return DECODER.disasm(self.get(start, end - start), start)

    def rtti(self, name):
        result = []
        for offset in find_all(self.types, name.encode('ascii') + b'\0'):
            td = self.typeva + offset - 16
            for ref in find_all(self.data, struct.pack('<I', td)):
                locator = self.datava + ref - 12
                if ref < 12 or self.data[ref-12:ref-8] != b'\x01\0\0\0':
                    continue
                if self.data[ref+8:ref+12] != struct.pack('<I', locator):
                    continue
                this_offset = struct.unpack_from('<I', self.data, ref - 8)[0]
                for vref in find_all(self.data, struct.pack('<Q', self.base + locator)):
                    vtable = self.datava + vref + 8
                    slots = []
                    for (address,) in struct.iter_unpack('<Q', self.data[vref+8:vref+8+8*48]):
                        rva = address - self.base
                        if not self.codeva <= rva < self.codeva + len(self.code):
                            break
                        slots.append(hex(rva))
                    if slots:
                        result.append(dict(td=hex(td), col=hex(locator), vtable=hex(vtable),
                                           this_offset=this_offset, slots=slots))
        return result

    def refs(self, targets, calls=False):
        pattern = rb'\xe8|\xe9' if calls else rb'(?:[\x40-\x4f][\x8d\x8b\x89\x3b\x39]|\x0f[\xb6\xb7\xbe\xbf])[\x05\x0d\x15\x1d\x25\x2d\x35\x3d]'
        possible = defaultdict(list)
        for match in re.finditer(pattern, self.code):
            offset = match.start()
            start, end = self.codeva + offset, self.codeva + match.end() + 4
            if match.end() + 4 <= len(self.code):
                target = end + struct.unpack_from('<i', self.code, match.end())[0]
                if target in targets:
                    possible[self.entry(start)].append((start, target))
        result = defaultdict(list)
        for function, group in possible.items():
            if function is None:
                continue
            lookup = dict(group)
            # Match target and operand on the instruction decoded from the unwind boundary.
            for ins in self.instructions(function, self.functions[function]):
                if ins.address not in lookup:
                    continue
                target = lookup[ins.address]
                if calls:
                    if ins.mnemonic not in ('call', 'jmp') or ins.operands[0].type != X86_OP_IMM or ins.operands[0].imm != target:
                        continue
                elif rip_target(ins) != target:
                    continue
                result[target].append((hex(ins.address), hex(function), ins.mnemonic))
        return result


def rip_target(ins):
    return next((ins.address + ins.size + op.mem.disp for op in ins.operands
                 if op.type == X86_OP_MEM and op.mem.base == X86_REG_RIP), None)


def scan(image):
    strings = {}
    for m in re.finditer(rb'[\x20-\x7e]{5,}\0', image.data):
        name = m.group()[:-1]
        if len(name) <= 180 and TOKENS.search(name):
            strings[image.datava + m.start()] = name.decode('ascii')
    descriptors = {image.typeva + m.start() - 16: m.group()[:-1].decode('ascii')
                   for m in re.finditer(rb'\.\?A[UV][?$@\w]+@@\0', image.types)
                   if TOKENS.search(m.group())}
    tables = {name: image.rtti(name) for name in descriptors.values()}
    references = image.refs(set(strings) | {int(t['vtable'], 16) for matches in tables.values() for t in matches})
    return {'binary': image.binary_record(),
            'strings': {hex(k): {'name': v, 'refs': references[k]} for k, v in strings.items()},
            'types': {name: {'descriptor': hex(k), 'tables': [dict(t, refs=references[int(t['vtable'], 16)]) for t in tables[name]]}
                      for k, name in descriptors.items()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('version', type=int, choices=CONFIG)
    parser.add_argument('operation', choices=('scan', 'dis', 'refs', 'calls'))
    parser.add_argument('addresses', nargs='*', type=lambda arg: int(arg, 16))
    args = parser.parse_args()
    image = Image(args.version)
    if args.operation == 'scan':
        result = scan(image)
        path = OUT / f'anchors_fm{args.version}.json'
        path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
        print(path.name, {k: len(result[k]) for k in ('strings', 'types')})
    elif args.operation in ('refs', 'calls'):
        for target, refs in image.refs(set(args.addresses), calls=args.operation == 'calls').items():
            print(hex(target), len(refs), refs[:80])
    else:
        for addr in args.addresses:
            entry = image.entry(addr)
            end = image.functions[entry] if entry is not None else addr + 32
            print(f'{addr:#x} ({entry and hex(entry)}..{end:#x})')
            for ins in image.instructions(addr, min(end, addr + 0x700)):
                target = rip_target(ins)
                print(f'{ins.address:08x} {ins.bytes.hex():26} {ins.mnemonic:8} {ins.op_str}', f' @ {target:#x}' if target is not None else '')


if __name__ == '__main__':
    main()
