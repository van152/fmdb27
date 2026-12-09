"""Read-only PE inspection. All addresses in displays and API are RVAs."""
from pathlib import Path
import bisect
import mmap
import re
import struct
import sys

import capstone
import numpy as np
import pefile

HERE = Path(__file__).resolve().parent
DLL = HERE.parents[1] / 'bin' / 'game_plugin.dll'


class Image:
    def __init__(self):
        self.file = DLL.open('rb')
        self.m = mmap.mmap(self.file.fileno(), 0, access=mmap.ACCESS_READ)
        self.pe = pefile.PE(data=self.m, fast_load=True)
        self.base = self.pe.OPTIONAL_HEADER.ImageBase
        ex = self.pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
        self.functions = list(struct.iter_unpack('<III', self.data(ex.VirtualAddress, ex.Size)))
        self.starts = [x[0] for x in self.functions]
        self.cs = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        self.cs.detail = True
        sec = self.pe.sections[0]
        self.code = np.frombuffer(self.m, dtype=np.uint8, count=sec.SizeOfRawData, offset=sec.PointerToRawData)
        self.origin = sec.VirtualAddress

    def data(self, rva, size):
        raw = self.pe.get_offset_from_rva(rva)
        return self.m[raw:raw + size]

    def fun(self, addr):
        i = bisect.bisect_right(self.starts, addr) - 1
        if i >= 0 and addr < self.functions[i][1]:
            return self.functions[i][:2]
        return None

    def ins(self, addr, size):
        return self.cs.disasm(self.data(addr, size), addr)

    def strings(self, pat):
        test = re.compile(pat, re.I)
        for s in self.pe.sections[1:4]:
            for hit in re.compile(rb'[ -~]{4,}').finditer(self.m, s.PointerToRawData, s.PointerToRawData+s.SizeOfRawData):
                if test.search(hit.group()):
                    yield s.VirtualAddress + hit.start() - s.PointerToRawData, hit.group().decode()

    def references(self, targets, call=False):
        # Prefilter rel32 encodings, then validate candidates at actual instruction boundaries.
        a = self.code
        if call:
            pos = np.flatnonzero((a[:-5] == 0xe8) | (a[:-5] == 0xe9))
            disp = pos + 1
        else:
            pos = np.flatnonzero(((a[:-6] == 0x8d) | (a[:-6] == 0x8b) | (a[:-6] == 0x89)) & ((a[1:-5] & 0xc7) == 5))
            disp = pos + 2
        rel = np.zeros(len(pos), dtype=np.uint32)
        for i in range(4):
            rel |= a[disp+i].astype(np.uint32) << (8*i)
        dst = (disp + 4 + self.origin + rel.view(np.int32))
        for k in np.flatnonzero(np.isin(dst, list(targets))):
            addr = int(pos[k]) + self.origin
            bounds = self.fun(addr)
            if not bounds:
                continue
            for ins in self.ins(bounds[0], addr - bounds[0] + 15):
                if ins.address > addr:
                    break
                if ins.address + ins.size == int(disp[k])+self.origin+4 and ins.address <= addr and (ins.mnemonic in ('jmp','call') if call else 'rip' in ins.op_str):
                    yield int(dst[k]), ins.address, bounds[0]

    def rtti(self, name):
        for rva, s in self.strings(re.escape(name.encode()) + b'$'):
            if s != name:
                continue
            td = rva-16
            for raw in self.find(struct.pack('<I',td)):
                col = self.pe.get_rva_from_offset(raw)-12
                if self.data(col,4) != b'\1\0\0\0' or struct.unpack('<I',self.data(col+20,4))[0]!=col:
                    continue
                for ptr in self.find(struct.pack('<Q',self.base+col)):
                    vt = self.pe.get_rva_from_offset(ptr)+8
                    slots=[]
                    for (v,) in struct.iter_unpack('<Q',self.data(vt, 8*128)):
                        if not self.origin <= v-self.base < self.origin+len(self.code): break
                        slots.append(v-self.base)
                    yield td,col,vt,slots

    def find(self, needle):
        start=0
        while (at:=self.m.find(needle,start,0x5a13200))>=0:
            yield at
            start=at+1


def main(args):
    im=Image()
    mode,*items=args
    if mode in ('strings','xref'):
        ss=dict(im.strings(items[0].encode()))
        for addr,s in ss.items(): print(hex(addr),s[:260])
        if mode=='xref':
            for dst,addr,fn in im.references(ss): print(hex(fn),hex(addr),'=>',hex(dst),ss[dst][:100])
    elif mode=='calls':
        for dst,addr,fn in im.references([int(x,16) for x in items],True): print(hex(fn),hex(addr),'=>',hex(dst))
    elif mode=='rtti':
        for s in items:
            for td,col,vt,slots in im.rtti(s): print(s,hex(td),hex(col),hex(vt),[hex(i) for i in slots])
    elif mode=='dis':
        for spec in items:
            fields=spec.split(':'); addr=int(fields[0],16); bounds=im.fun(addr); print('function', bounds and tuple(map(hex,bounds)))
            if bounds:
                start = bounds[0]
                stop = min(bounds[1], addr + int(fields[1],16)) if len(fields)>1 else bounds[1]
            else:
                if len(fields) < 2:
                    raise ValueError('Supply an instruction boundary and a byte count for leaf code')
                start, stop = addr, addr + int(fields[1],16)
            for i in im.ins(start, stop-start):
                if i.address >= addr:
                    print(hex(i.address),i.mnemonic,i.op_str)

if __name__=='__main__': main(sys.argv[1:])
