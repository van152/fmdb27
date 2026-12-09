"""Inspect selected FM27 simulation data and x64 code. All addresses are RVAs."""
import argparse
import bisect
import hashlib
import re
import struct
import sys
from pathlib import Path

import capstone
import numpy as np
import pefile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DLL = ROOT / 'bin' / 'game_plugin.dll'
EXPECTED = '4781439443abfb4b8197de03f1bed5b76063c862d014cfe01c5f54d83c9875ee'
ME = (0x4700000, 0x49B0000)
DATA = (0x4C36000, 0x57E8000)


class Image:
    def __init__(self):
        self.pe = pefile.PE(str(DLL), fast_load=True)
        directory = self.pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
        self.funcs = dict((a,b) for a,b,_ in struct.iter_unpack('<III',self.get(directory.VirtualAddress,directory.Size)) if a < b)
        self.starts = sorted(self.funcs)
        self.cs = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        self.cs.detail = True

    def get(self, rva, n):
        return self.pe.get_data(rva, n)

    def owner(self, rva):
        i = bisect.bisect_right(self.starts, rva)-1
        if i >= 0 and rva < self.funcs[self.starts[i]]:
            return self.starts[i]

    def instructions(self, a, b):
        return self.cs.disasm(self.get(a,b-a),a)

    def listing(self, a, b):
        for i in self.instructions(a,b):
            line = f'{i.address:08x} {i.bytes.hex():24s} {i.mnemonic} {i.op_str}'
            for operand in i.operands:
                if operand.type == capstone.x86.X86_OP_MEM and operand.mem.base == capstone.x86.X86_REG_RIP:
                    target = i.address+i.size+operand.mem.disp
                    line += f' ; @{target:#x}'
                    if DATA[0] <= target < DATA[1]:
                        raw = self.get(target,80)
                        label = raw.split(b'\0')[0]
                        if len(label)>2 and label.isascii() and label.isalnum():
                            line += ' '+repr(label)
                        elif operand.size == 4:
                            line += ' '+str(struct.unpack_from('<f',raw)[0])
            yield line

    def constants(self, targets, a, b):
        raw = self.get(a,b-a)
        disps = np.ndarray((len(raw)-3,), dtype='<i4', buffer=raw, strides=(1,))
        resolved = np.arange(a+4,b+1,dtype=np.int64)+disps
        for t in targets:
            for pos in np.flatnonzero(resolved == t):
                end = a+int(pos)+4
                start = self.owner(end-1)
                if start is None:
                    continue
                for i in self.instructions(max(start,end-15),end):
                    if i.address+i.size==end and any(o.type==capstone.x86.X86_OP_MEM and o.mem.base==capstone.x86.X86_REG_RIP and end+o.mem.disp==t for o in i.operands):
                        print(hex(t),hex(start),hex(i.address),i.mnemonic,i.op_str)
                        break
                else:
                    print(hex(t),hex(start),hex(end),'operand end candidate')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode',choices=['strings','dis','func','refs','field'])
    parser.add_argument('args',nargs='+')
    ns=parser.parse_args()
    im=Image()
    if ns.mode=='strings':
        raw=im.get(DATA[0],DATA[1]-DATA[0]); pattern=re.compile(ns.args[0],re.I)
        for m in re.finditer(rb'[\x20-\x7e]{4,}',raw):
            value=m.group().decode('ascii')
            if pattern.search(value): print(hex(DATA[0]+m.start()),value[:360])
        return
    v=[int(x,16) for x in ns.args]
    if ns.mode=='refs': im.constants(v[2:],*v[:2]); return
    if ns.mode=='field':
        a,b,field=v; data=im.get(a,b-a)
        for m in re.finditer(re.escape(struct.pack('<I',field)),data):
            p=a+m.start(); start=im.owner(p)
            if start is not None: print(hex(start),hex(p),data[m.start()-5:m.end()+6].hex())
        return
    if ns.mode=='func':
        a=im.owner(v[0]); b=im.funcs[a]
    else: a,b=v
    print('\n'.join(im.listing(a,b)))


if __name__=='__main__': main()
