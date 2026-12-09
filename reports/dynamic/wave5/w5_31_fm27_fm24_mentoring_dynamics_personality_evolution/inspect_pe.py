"""Read only the named PE sections needed for mentoring analysis."""
from bisect import bisect_right
from pathlib import Path
import struct
import re
import capstone

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PATHS = {'27': ROOT/'bin/game_plugin.dll', '24': ROOT/'bin/fm24/fm.exe'}
ALLOW = {'27': ('.xtext','.text','.xdata','.xcode'), '24': ('.sdata','.idata','.xtls','.xcode')}

class Image:
    def __init__(self, game):
        self.game = game
        self.path = PATHS[game]
        self.parts = {}
        with self.path.open('rb') as f:
            h = f.read(512)
            f.seek(struct.unpack_from('<I',h,60)[0]); header = f.read(24)
            assert header[:4] == b'PE\0\0'
            count = struct.unpack_from('<H',header,6)[0]
            opt = f.read(struct.unpack_from('<H',header,20)[0]); self.base = struct.unpack_from('<Q',opt,24)[0]
            exc, size = struct.unpack_from('<II',opt,112+3*8)
            sections = f.read(40*count)
            for i in range(count):
                name = sections[i*40:i*40+8].rstrip(b'\0').decode()
                if name in ALLOW[game]:
                    va, length, off = struct.unpack_from('<III',sections,i*40+12)
                    f.seek(off); self.parts[name] = (va,f.read(length))
        rows = list(struct.iter_unpack('<III',self.get(exc,size)))
        self.bounds = {a:b for a,b,_ in rows if b>a}; self.starts = sorted(self.bounds)
        self.cs = capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64)
        self.code, self.data, self.types, _ = ALLOW[game]

    def get(self, addr, size):
        for start, data in self.parts.values():
            if start <= addr and addr+size <= start+len(data): return data[addr-start:addr-start+size]
        raise ValueError(f'outside permitted sections: {addr:#x}+{size:#x}')

    def hits(self, section, needle):
        start,data = self.parts[section]; i = data.find(needle)
        while i >= 0:
            yield start+i
            i = data.find(needle,i+1)

    def vtables(self, name):
        result = []
        for s in self.hits(self.types, b'.?AV'+name.encode()+b'@@\0'):
            td = s-16
            for ptr in self.hits(self.data,struct.pack('<I',td)):
                col = ptr-12
                if self.get(col,4)!=b'\1\0\0\0' or self.get(col+20,4)!=struct.pack('<I',col): continue
                for ref in self.hits(self.data,struct.pack('<Q',self.base+col)):
                    v = ref+8; slots=[]
                    for q, in struct.iter_unpack('<Q',self.get(v,8*384)):
                        r=q-self.base; start,data=self.parts[self.code]
                        if not start <= r < start+len(data): break
                        slots.append(r)
                    result.append((v,slots))
        return result

    def owner(self,r):
        i=bisect_right(self.starts,r)-1
        if i>=0 and r<self.bounds[self.starts[i]]: return self.starts[i]

    def dis(self,r,n=None):
        end = self.bounds.get(r,r+128) if n is None else r+n
        return list(self.cs.disasm_lite(self.get(r,end-r),r))

    def refs(self,target,pattern=b'\xe8'):
        start,data=self.parts[self.code]
        # These are byte-pattern candidates; confirm boundaries in the caller.
        answer=[]
        for m in re.finditer(re.escape(pattern),data):
            i=m.end()
            if i+4<=len(data) and start+i+4+struct.unpack_from('<i',data,i)[0]==target: answer.append(start+m.start())
        return answer

if __name__=='__main__':
    import sys
    pe=Image(sys.argv[1])
    for arg in sys.argv[2:]:
        if arg.startswith('0x'):
            for a,l,m,o in pe.dis(int(arg,16)): print(f'{a:09x} {m:8} {o}')
        elif arg.startswith('@'):
            for a in pe.refs(int(arg[1:],16)): print(hex(a),hex(pe.owner(a) or 0))
        else:
            for v,slots in pe.vtables(arg): print(arg,hex(v),len(slots),' '.join(f'{i}:{r:x}' for i,r in enumerate(slots)))
