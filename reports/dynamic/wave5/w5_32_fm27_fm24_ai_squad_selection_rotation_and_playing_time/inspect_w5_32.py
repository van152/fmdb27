import argparse
import hashlib
import json
import re
import struct
from bisect import bisect_right
from pathlib import Path

import numpy as np
from capstone import CS_ARCH_X86, CS_MODE_64, Cs

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PATHS = {'FM27': 'bin/game_plugin.dll', 'FM24': 'bin/fm24/fm.exe'}


class Image:
    def __init__(self, game):
        self.game = game
        self.path = ROOT / PATHS[game]
        self.file = self.path.open('rb')
        self.sections = {}
        self.skipped = []
        self.cache = {}
        self.file.seek(0x3C)
        pe = struct.unpack('<I', self.file.read(4))[0]
        self.file.seek(pe)
        signature, _, nsec, self.timestamp, _, _, size, _ = struct.unpack('<4sHHIIIHH', self.file.read(24))
        assert signature == b'PE\0\0'
        hdr = self.file.read(size)
        assert struct.unpack_from('<H', hdr)[0] == 0x20B
        self.base = struct.unpack_from('<Q', hdr, 24)[0]
        exception_rva, exception_size = struct.unpack_from('<II', hdr, 112+3*8)
        for _ in range(nsec):
            name, vsize, rva, rawsize, raw, *_ = struct.unpack('<8sIIIIIIHHI', self.file.read(40))
            name = name.split(b'\0', 1)[0].decode('ascii')
            if name.lower().startswith('.arch'):
                self.skipped.append((raw, rawsize))
            else:
                self.sections[name] = (rva, vsize, raw, rawsize)
        self.code_name = '.xtext' if game == 'FM27' else '.sdata'
        self.code_rva = self.sections[self.code_name][0]
        self.code = self.section(self.code_name)
        p = np.frombuffer(self.at(exception_rva, exception_size // 12 * 12), dtype='<u4').reshape(-1,3)
        start, end = self.code_rva, self.code_rva + len(self.code)
        self.functions = sorted((int(a), int(b)) for a,b,_ in p if start <= a < b <= end)
        self.starts = [a for a,b in self.functions]
        self.cs = Cs(CS_ARCH_X86, CS_MODE_64)

    def raw_read(self, start, size):
        if any(size and n and start < a+n and a < start+size for a,n in self.skipped):
            raise ValueError('Forbidden raw range')
        self.file.seek(start)
        result = self.file.read(size)
        if len(result) != size:
            raise ValueError('Short raw read')
        return result

    def section(self, name):
        if name not in self.cache:
            _, _, raw, size = self.sections[name]
            self.cache[name] = self.raw_read(raw, size)
        return self.cache[name]

    def at(self, address, size):
        for name, (rva, _, raw, rawsize) in self.sections.items():
            if rva <= address and address + size <= rva+rawsize:
                offset = address-rva
                if name in self.cache:
                    return self.cache[name][offset:offset+size]
                return self.raw_read(raw+offset, size)
        raise ValueError(f'Unmapped or excluded RVA {address:#x}')

    def func(self, rva):
        index = bisect_right(self.starts, rva)-1
        return self.functions[index] if index >= 0 and rva < self.functions[index][1] else None

    def dump(self, rva, stop=None):
        if stop is None:
            bounds = self.func(rva)
            rva, stop = bounds if bounds else (rva, rva+0x80)
        for inst in self.cs.disasm(self.at(rva, stop-rva), rva):
            print(f'{inst.address:09x}  {inst.bytes.hex():24} {inst.mnemonic:9} {inst.op_str}')

    def strings(self, pattern):
        names = ('.xtext', '.text', '.sdata', '.idata') if self.game == 'FM27' else ('.sdata', '.idata')
        for name in names:
            base = self.sections[name][0]
            data = self.section(name)
            for match in re.finditer(rb'[ -~]{5,}\x00|(?:[ -~]\x00){5,}\x00\x00', data):
                value = match[0]
                wide = value[1] == 0
                value = value[:-2].decode('utf-16le') if wide else value[:-1].decode('ascii')
                if pattern.search(value):
                    yield base+match.start(), value

    def refs(self, targets, kind):
        # Relative displacement candidates, then instruction-level validation.
        targets = np.array(sorted(set(targets)), dtype=np.int64)
        if not len(targets):
            return
        data = self.code
        for start in range(4, len(data)-4, 1<<20):
            stop = min(start+(1<<20), len(data)-4)
            prefixes = np.frombuffer(data, dtype='u1', count=stop-start, offset=start-1)
            mask = ((prefixes == 0xe8) | (prefixes == 0xe9)) if kind == 'call' else ((prefixes & 0xc7) == 5)
            offsets = np.flatnonzero(mask)+start
            raw = np.frombuffer(data, dtype=np.dtype(('<i4', (1,))), count=0)
            raw = np.ndarray((len(data)-3,), dtype='<i4', buffer=data, strides=(1,))
            values = raw[offsets].astype(np.int64) + offsets + self.code_rva+4
            indices = np.searchsorted(targets, values).clip(max=len(targets)-1)
            for pos, value in zip(offsets[targets[indices] == values], values[targets[indices] == values]):
                pos, value = int(pos), int(value)
                if kind == 'call':
                    ins = next(self.cs.disasm(data[pos-1:pos+4], self.code_rva+pos-1), None)
                    if ins and ins.mnemonic in ('call','jmp') and ins.op_str == hex(value):
                        yield ins.address, value, self.func(ins.address), ins.mnemonic
                    continue
                for k in (4, 3, 2):
                    ins = next(self.cs.disasm(data[pos-k:pos+4], self.code_rva+pos-k), None)
                    displacement = value-(self.code_rva+pos+4)
                    operand = f'rip {"+" if displacement >= 0 else "-"} {abs(displacement):#x}'
                    if ins and ins.size == k+4 and operand in ins.op_str and ins.mnemonic in ('lea','mov','movzx','movsx','movsxd','movss','movsd','movups','movaps'):
                        yield ins.address, value, self.func(ins.address), ins.mnemonic
                        break

    def fingerprint(self):
        digest = hashlib.sha256()
        for name in sorted(self.sections):
            rva, size, raw, rawsize = self.sections[name]
            digest.update(struct.pack('<IIII', rva,size,raw,rawsize))
            digest.update(name.encode('ascii') + b'\0')
            for start in range(raw, raw+rawsize, 1<<20):
                digest.update(self.raw_read(start, min(1<<20,raw+rawsize-start)))
        return {'path': PATHS[self.game], 'size': self.path.stat().st_size, 'image_base': hex(self.base), 'timestamp': hex(self.timestamp), 'sha256_allowed_sections': digest.hexdigest(), 'excluded_section_count': len(self.skipped), 'runtime_function_records': len(self.functions)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('game', choices=PATHS)
    parser.add_argument('kind', choices=('strings','rip','call','dump','binary'))
    parser.add_argument('values', nargs='*')
    args = parser.parse_args()
    image = Image(args.game)
    if args.kind == 'strings':
        result = [[hex(a),s] for a,s in image.strings(re.compile(args.values[0], re.I))]
        (HERE / f'strings_{args.game}.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
        for a,s in result[:300]:
            print(a,s[:230])
        print(f'{len(result)} matches in {len(image.functions)} code ranges')
    elif args.kind == 'binary':
        print(json.dumps(image.fingerprint()))
    elif args.kind == 'dump':
        image.dump(*[int(a,16) for a in args.values])
    else:
        targets = [int(a,16) for a in args.values]
        for a,b,bounds,mnemonic in image.refs(targets,args.kind):
            print(f'{a:09x} -> {b:09x}  {mnemonic}  {" ".join(hex(x) for x in bounds) if bounds else "no pdata"}')


if __name__ == '__main__':
    main()
