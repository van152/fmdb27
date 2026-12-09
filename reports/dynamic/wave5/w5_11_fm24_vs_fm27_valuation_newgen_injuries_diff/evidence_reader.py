"""Read only PE headers and the two simulation sections of each image."""
from pathlib import Path
import struct
import hashlib
import numpy as np
from capstone import Cs, CS_ARCH_X86, CS_MODE_64
from capstone.x86 import X86_OP_MEM, X86_REG_RIP

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FILES = {'24': ('bin/fm24/fm.exe', '.sdata', '.idata'), '27': ('bin/game_plugin.dll', '.xtext', '.text')}

class Image:
    def __init__(self, version):
        file, code, data = FILES[version]
        self.path = ROOT / file
        self.sections = {}
        with self.path.open('rb') as f:
            f.seek(60)
            f.seek(struct.unpack('<I', f.read(4))[0])
            assert f.read(4) == b'PE\0\0'
            coff = f.read(20)
            optional = f.read(struct.unpack_from('<H', coff, 16)[0])
            self.base = struct.unpack_from('<Q', optional, 24)[0]
            headers = [f.read(40) for _ in range(struct.unpack_from('<H', coff, 2)[0])]
            for h in headers:
                name = h[:8].rstrip(b'\0').decode()
                if name in (code, data):
                    vs, rva, size, off = struct.unpack_from('<4I', h, 8)
                    f.seek(off)
                    self.sections[name] = (rva, f.read(min(size, vs)))
        self.code_base, self.code = self.sections[code]
        self.data_base, self.data = self.sections[data]
        self.md = Cs(CS_ARCH_X86, CS_MODE_64)
        self.md.detail = True

    def get(self, addr, size):
        for base, block in self.sections.values():
            if base <= addr and addr + size <= base + len(block):
                return block[addr-base:addr-base+size]
        raise ValueError(f'Outside simulation sections: {addr:#x}/{size}')

    def ins(self, addr, n):
        return self.md.disasm(self.get(addr, n), addr)

    def search(self, pattern, data=False):
        base, block = (self.data_base, self.data) if data else (self.code_base, self.code)
        offset = block.find(pattern)
        while offset >= 0:
            yield base + offset
            offset = block.find(pattern, offset+1)

    def refs(self, target):
        # Candidate disp32 ending immediately before next RIP, including direct calls.
        for start in range(0, len(self.code)-3, 2**20):
            n = min(2**20, len(self.code)-3-start)
            window = np.ndarray((n,), dtype='<i4', buffer=self.code, offset=start, strides=(1,))
            diff = target - (np.arange(n, dtype=np.int64)+start+self.code_base+4)
            for idx in np.flatnonzero(window == diff):
                yield self.code_base + start + int(idx) + 4

    def references(self, target):
        for end in self.refs(target):
            matches = []
            for delta in range(5, 12):
                addr = end-delta
                i = next(self.ins(addr, delta), None)
                if i is None or i.address+i.size != end:
                    continue
                if target in self.targets(i) or (i.mnemonic in ('call','jmp') and i.op_str == hex(target)):
                    matches.append(i)
            if matches:
                yield matches[-1]

    @staticmethod
    def targets(i):
        return [i.address+i.size+o.mem.disp for o in i.operands if o.type==X86_OP_MEM and o.mem.base==X86_REG_RIP]

    def row(self, i):
        result = dict(rva=hex(i.address), raw=i.bytes.hex(), asm=i.mnemonic+' '+i.op_str)
        for target in self.targets(i):
            result['target']=hex(target)
            if self.data_base <= target <= self.data_base+len(self.data)-8:
                b = self.get(target,8)
                result['data8']=b.hex()
                if i.mnemonic.endswith(('ss','sd')):
                    result['scalar']=struct.unpack_from('<f' if i.mnemonic.endswith('ss') else '<d',b)[0]
        return result

    def listing(self, addr, size):
        for i in self.ins(addr,size):
            r=self.row(i)
            print(r['rva'],r['raw'],r['asm'],r.get('target',''),r.get('scalar',''))

if __name__ == '__main__':
    import sys
    img=Image(sys.argv[1]); cmd=sys.argv[2]; args=sys.argv[3:]
    if cmd=='dis': img.listing(*[int(x,0) for x in args])
    elif cmd=='hex': print(img.get(*[int(x,0) for x in args]).hex(' '))
    elif cmd=='refs':
        for a in args: print(a,[(hex(i.address),i.mnemonic,i.op_str) for i in img.references(int(a,0))][:140])
    elif cmd=='search':
        for a in args:
            pattern=bytes.fromhex(a); print(a,[hex(x) for x in img.search(pattern,True)][:80])
    elif cmd=='strings':
        for a in args: print(a,[hex(x) for x in img.search(a.encode(),True)][:45])
