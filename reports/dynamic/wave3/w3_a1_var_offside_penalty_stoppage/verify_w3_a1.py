"""FM27 build 26797085. Offline PE analysis; addresses are RVAs."""
import bisect
import hashlib
import json
import struct
import sys
from collections import deque
from functools import lru_cache
from pathlib import Path

import capstone
import numpy as np
import pefile

sys.dont_write_bytecode = True
OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
DLL = ROOT / 'bin/game_plugin.dll'
CAP = ROOT / 'captures/wave2_dynamic'
CAT = OUT / 'var_offside_penalty_stoppage_rvas.json'


class Image:
    def __init__(self):
        self.pe = pefile.PE(str(DLL), fast_load=True)
        self.base = self.pe.OPTIONAL_HEADER.ImageBase
        directory = self.pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
        rows = struct.iter_unpack('<III', self.get(directory.VirtualAddress, directory.Size))
        self.ends = {start: end for start, end, _ in rows if start < end}
        self.starts = sorted(self.ends)
        self.cs = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        self.code = self.pe.sections[0].get_data()
        self.origin = self.pe.sections[0].VirtualAddress

    def get(self, addr, size):
        return self.pe.get_data(addr, size)

    def owner(self, addr):
        i = bisect.bisect_right(self.starts, addr) - 1
        if i >= 0 and addr < self.ends[self.starts[i]]:
            return self.starts[i]

    def dis(self, addr, end):
        return list(self.cs.disasm_lite(self.get(addr, end - addr), addr))

    def refs(self, opcode, target):
        """Find a relative operand immediately following an exact opcode prefix."""
        import re
        offsets = np.fromiter((m.start() for m in re.finditer(re.escape(opcode), self.code)), dtype=np.int64)
        offsets = offsets[offsets + len(opcode) + 4 <= len(self.code)]
        disps = np.ndarray((len(self.code)-3,), dtype='<i4', buffer=self.code, strides=(1,))
        return (offsets[offsets + self.origin + len(opcode) + 4 + disps[offsets + len(opcode)] == target] + self.origin).tolist()

    @lru_cache(maxsize=None)
    def edges(self, start):
        # Decode reachable blocks only. Computed jumps are a frontier.
        if start not in self.ends:
            return ()
        end = self.ends[start]
        pending = [start]
        seen = set()
        edges = []
        while pending:
            block = pending.pop()
            if block in seen or not start <= block < end:
                continue
            for addr, size, op, arg in self.cs.disasm_lite(self.get(block,end-block),block):
                if addr in seen:
                    break
                seen.add(addr)
                direct = int(arg,16) if arg.startswith('0x') and ',' not in arg else None
                if op == 'call' and direct is not None:
                    edges.append((addr, direct))
                if op.startswith('j') and direct is not None:
                    if start <= direct < end:
                        pending.append(direct)
                    elif op == 'jmp' and direct in self.ends:
                        edges.append((addr,direct))
                if op in ('jmp','int3','ud2') or op.startswith('ret'):
                    break
        return tuple(sorted(edges))


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))
