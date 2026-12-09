"""Read-only PE navigation for the two game builds. Addresses are RVAs."""
from pathlib import Path
import bisect
import mmap
import re
import struct
import sys
from capstone import Cs, CS_ARCH_X86, CS_MODE_64

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FILES = {'27': 'bin/game_plugin.dll', '24': 'bin/fm24/fm.exe'}
DIS = Cs(CS_ARCH_X86, CS_MODE_64)

class Game:
    def __init__(self, build):
        self.file = (ROOT / FILES[build]).open('rb')
        self.m = mmap.mmap(self.file.fileno(), 0, access=mmap.ACCESS_READ)
        pe = self.u32(60)
        assert self.m[pe:pe+4] == b'PE\0\0'
        opt = pe + 24
        self.base = struct.unpack_from('<Q', self.m, opt+24)[0]
        self.sections = []
        headers = opt + struct.unpack_from('<H', self.m, pe+20)[0]
        for i in range(struct.unpack_from('<H', self.m, pe+6)[0]):
            h = headers+40*i
            vs, rva, size, raw = struct.unpack_from('<4I', self.m, h+8)
            self.sections.append((rva,raw,min(size,vs),self.m[h:h+8].strip(b'\0')))
        table, size = struct.unpack_from('<II', self.m, opt+112+3*8)
        at = self.off(table)
        self.funcs = [(a,b) for a,b,_ in struct.iter_unpack('<III', self.m[at:at+size]) if a<b]
        self.funcs.sort()
        self.code = next(x for x in self.sections if x[3] == (b'.xtext' if build=='27' else b'.sdata'))

    def u32(self, off): return struct.unpack_from('<I',self.m,off)[0]
    def off(self, addr):
        return next(raw+addr-va for va,raw,n,_ in self.sections if 0 <= addr-va < n)
    def rva(self, off):
        return next(va+off-raw for va,raw,n,_ in self.sections if 0 <= off-raw < n)
    def bounds(self, addr):
        idx = bisect.bisect_right(self.funcs,(addr,1<<32))-1
        if idx<0 or self.funcs[idx][1]<=addr: raise ValueError(hex(addr))
        return self.funcs[idx]
    def block(self,a,b):
        o = self.off(a)
        return list(DIS.disasm(self.m[o:o+b-a],a))
    def hits(self, pattern):
        for _, raw, n, name in self.sections:
            if name != b'.arch' and n:
                yield from re.compile(pattern).finditer(self.m, raw, raw+n)

    def tables(self, name):
        hit = next(self.hits(re.escape(b'.?AV'+name.encode()+b'@@\0')), None)
        if hit is None: return []
        at = hit.start()
        td = self.rva(at-16)
        tabs=[]
        for hit in self.hits(re.escape(struct.pack('<I',td))):
            loc = hit.start()-12
            if loc<0 or self.u32(loc)!=1 or self.u32(loc+20)!=self.rva(loc): continue
            for ref in self.hits(re.escape(struct.pack('<Q',self.base+self.rva(loc)))):
                p=ref.end(); tab=self.rva(p); slots=[]
                while p+8<=len(self.m):
                    f=struct.unpack_from('<Q',self.m,p)[0]-self.base
                    if not self.code[0]<=f<self.code[0]+self.code[2]: break
                    slots.append(f); p+=8
                if slots: tabs.append((tab,slots))
        return tabs
    def refs(self, target, kind):
        import numpy as np
        va,raw,n,_=self.code
        # rel32 call, or RIP-relative LEA with no trailing immediate.
        pattern = b'\xe8' if kind=='call' else rb'[\x48\x4c]\x8d[\x05\x0d\x15\x1d\x25\x2d\x35\x3d]'
        length = 1 if kind=='call' else 3
        offsets=np.fromiter((m.start() for m in re.compile(pattern).finditer(self.m,raw,raw+n-6)),dtype=np.int64)
        disp=np.ndarray((len(self.m)-3,),dtype='<i4',buffer=self.m,strides=(1,))[offsets+length]
        return list(map(int,(offsets-raw+va)[offsets-raw+va+length+4+disp==target]))

if __name__=='__main__':
    g=Game(sys.argv[1]); cmd=sys.argv[2]
    for arg in sys.argv[3:]:
        if cmd=='tables':
            for t,slots in g.tables(arg): print(arg,hex(t),' '.join(f'{i}:{x:x}' for i,x in enumerate(slots)))
        elif cmd in ('call','lea'): print(arg,[hex(x) for x in g.refs(int(arg,16),cmd)])
        elif cmd=='strings':
            for h in g.hits(b'(?i)'+arg.encode()):
                o=h.start(); a=g.m.rfind(b'\0',max(0,o-100),o)+1; b=g.m.find(b'\0',h.end(),h.end()+150); s=g.m[max(a,o-100):b if b!=-1 else h.end()];
                if s.isascii() and s.decode().isprintable(): print(hex(g.rva(o)),s.decode())
        else:
            parts=[int(x,16) for x in arg.split('-')]; a,b=parts if len(parts)==2 else g.bounds(parts[0]); print(hex(a),hex(b))
            for i in g.block(a,b): print(f'{i.address:08x} {i.mnemonic:8} {i.op_str}')
