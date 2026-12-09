import argparse
import bisect
import mmap
import re
import struct
from pathlib import Path

import capstone
import numpy as np
import pefile

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
FILES = {'27': ROOT / 'bin/game_plugin.dll', '24': ROOT / 'bin/fm24/fm.exe'}


class Image:
    def __init__(self, version):
        self.file = FILES[version].open('rb')
        header = self.file.read(4096)
        nt, = struct.unpack_from('<I', header, 60)
        count, = struct.unpack_from('<H', header, nt + 6)
        size, = struct.unpack_from('<H', header, nt + 20)
        opt = nt + 24
        self.base, = struct.unpack_from('<Q', header, opt + 24)
        self.sections = []
        for j in range(count):
            pos = opt + size + 40 * j
            name, _, rva, length, offset = struct.unpack_from('<8sIIII', header, pos)
            self.sections.append((name.rstrip(b'\0'), rva, offset, length))
        limit = next((o for name, _, o, _ in self.sections if name == b'.arch'), 0)
        self.raw = mmap.mmap(self.file.fileno(), limit, access=mmap.ACCESS_READ)
        self.text = next(s for s in self.sections if s[0] == (b'.sdata' if version == '24' else b'.xtext'))
        directory, length = struct.unpack_from('<II', header, opt + 112 + 24)
        self.file.seek(self.off(directory))
        self.funcs = np.frombuffer(self.file.read(length), '<u4', length // 12 * 3).reshape(-1, 3)
        self.starts = self.funcs[:, 0].copy()
        self.cs = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        self.cs.detail = True

    def off(self, rva):
        return next(o + rva - a for name, a, o, n in self.sections if name != b'.arch' and a <= rva < a + n)

    def region(self, addr):
        i = bisect.bisect_right(self.starts, addr) - 1
        a, b, _ = map(int, self.funcs[i])
        return (a, b) if a <= addr < b else (addr, addr + 64)

    def data(self, addr, size):
        o = self.off(addr)
        return self.raw[o:o + size]

    def dis(self, a, b):
        return self.cs.disasm(self.data(a, b - a), a)

    def dump(self, a, b):
        for i in self.dis(a, b):
            notes = []
            for op in i.operands:
                if op.type == capstone.x86.X86_OP_MEM and op.mem.base == capstone.x86.X86_REG_RIP:
                    r = i.address + i.size + op.mem.disp
                    try:
                        data = self.data(r, 100)
                        s = re.match(rb'[ -~]{4,}', data)
                        val = s[0].decode() if s else data[:8].hex()
                        notes.append(f'{r:x} {val}')
                    except StopIteration:
                        pass
            print(f'{i.address:08x} {i.mnemonic:9} {i.op_str:42}', ' '.join(notes))

    def strings(self, pat):
        for name, a, o, n in self.sections:
            if name not in (b'.rdata', b'.data', b'.text', b'.sdata', b'.idata', b'.xtls'):
                continue
            for m in re.finditer(pat.encode(), self.raw[o:o+n], re.I):
                pos = o + m.start()
                l = pos
                while l > max(o, pos-300) and 32 <= self.raw[l-1] < 127:
                    l -= 1
                e = pos
                while e < min(o+n,pos+400) and 32 <= self.raw[e] < 127:
                    e += 1
                yield a+l-o, self.raw[l:e].decode('ascii', 'replace')

    def refs(self, targets, calls=False):
        _, a, o, n = self.text
        # Scan unaligned relative displacements. Decode in function context before use.
        low, high = min(targets), max(targets)
        for j in range(0,n-4,2**21):
            size = min(2**21,n-4-j)
            d = np.lib.stride_tricks.sliding_window_view(np.frombuffer(self.raw, 'u1', size+3, o+j),4).view('<i4').reshape(-1)
            t = np.arange(a+j+4,a+j+4+size,dtype=np.int64) + d
            hits = np.flatnonzero((t >= low) & (t <= high))
            for k in hits:
                v = int(t[k]); ix = j+int(k)
                if v in targets and (not calls or self.raw[o+ix-1] in (0xe8,0xe9)):
                    yield a+ix, v


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('version',choices=FILES)
    ap.add_argument('mode',choices=['strings','refs','calls','dump','strrefs','sections'])
    ap.add_argument('args',nargs='*')
    opts = ap.parse_args(); im = Image(opts.version)
    if opts.mode == 'sections':
        print(im.sections); return
    if opts.mode in ('strings','strrefs'):
        found = dict(im.strings(opts.args[0]))
        if opts.mode == 'strings':
            for a,s in found.items(): print(f'{a:x} {s}')
            return
        targets = set(found)
    else:
        nums = [int(x,16) for x in opts.args]; targets = set(nums); found = {}
    if opts.mode == 'dump':
        a,b = im.region(nums[0]) if len(nums)==1 else nums
        im.dump(a,b)
    elif targets:
        for p,v in im.refs(targets, opts.mode=='calls'):
            a,b = im.region(p)
            print(f'{a:x}-{b:x} disp@{p:x} -> {v:x}', found.get(v,''))


if __name__ == '__main__':
    main()
