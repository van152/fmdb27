"""Offline RVA queries against the FM27 image. Run with py -3.14 -B."""
import argparse
import bisect
import mmap
import re
import struct
from pathlib import Path

import capstone
import pefile

HERE = Path(__file__).resolve().parent
DLL = HERE.parents[1] / 'bin' / 'game_plugin.dll'
LOW, HIGH = 0x4700000, 0x49B0000


class Image:
    def __init__(self):
        self.file = DLL.open('rb')
        self.data = mmap.mmap(self.file.fileno(), 0, access=mmap.ACCESS_READ)
        self.pe = pefile.PE(data=self.data, fast_load=True)
        entry = self.pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
        pdata = self.bytes(entry.VirtualAddress, entry.Size)
        self.bounds = sorted((a, b) for a, b, _ in struct.iter_unpack('<III', pdata) if a < b)
        self.starts = [a for a, _ in self.bounds]
        self.cs = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)

    def bytes(self, rva, count):
        i = self.pe.get_offset_from_rva(rva)
        return self.data[i:i + count]

    def function(self, rva):
        i = bisect.bisect_right(self.starts, rva) - 1
        if i >= 0 and rva < self.bounds[i][1]:
            return self.bounds[i]
        return None

    def dis(self, start, end):
        yield from self.cs.disasm_lite(self.bytes(start, end - start), start)

    def window(self, a, b):
        for addr, n, op, args in self.dis(a, b):
            m = re.search(r'\[rip ([+-]) (0x[0-9a-f]+)\]', args)
            extra = ''
            if m:
                r = addr + n + (1 if m[1] == '+' else -1) * int(m[2], 16)
                v = self.bytes(r, 8)
                extra = f' -> {r:#x} ({v.hex()})'
            print(f'{addr:08x} {self.bytes(addr,n).hex():22} {op} {args}{extra}')

    def scan(self, pattern):
        regex = re.compile(pattern, re.I)
        region = self.bytes(LOW, HIGH - LOW)
        # x64 RIP-relative LEA of a literal into a general register. Look up text only for mapped targets.
        for m in re.finditer(rb'[\x48\x4c]\x8d[\x05\x0d\x15\x1d\x25\x2d\x35\x3d](....)',region,re.S):
            addr = LOW + m.start()
            target = addr + 7 + struct.unpack('<i',m[1])[0]
            if not 0x4b00000 <= target < 0x5800000:
                continue
            val = self.bytes(target,150).split(b'\0')[0]
            if len(val) > 2 and all(32 <= b < 127 for b in val) and regex.search(val.decode()):
                print(f'{addr:#x} {target:#x} {val.decode()}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=['dis','refs','func','calls'])
    parser.add_argument('args', nargs='+')
    ns = parser.parse_args()
    im = Image()
    if ns.mode == 'refs':
        im.scan(ns.args[0])
    else:
        numbers = [int(x, 0) for x in ns.args]
        if ns.mode == 'dis':
            im.window(*numbers)
        elif ns.mode == 'func':
            for a in numbers:
                print(hex(a), im.function(a))
        else:
            raw = im.bytes(LOW, HIGH - LOW)
            for m in re.finditer(b'\xe8', raw):
                if m.start()+5 <= len(raw):
                    site = LOW + m.start()
                    dest = site + 5 + struct.unpack_from('<i',raw,m.start()+1)[0]
                    if dest in numbers:
                        print(hex(site),hex(dest),im.function(site))
