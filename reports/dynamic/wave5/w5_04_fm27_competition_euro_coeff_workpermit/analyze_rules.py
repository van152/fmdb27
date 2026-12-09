from pathlib import Path
import hashlib
import json
import re
import struct

import capstone
import numpy as np
import pefile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DLL = ROOT / 'bin/game_plugin.dll'
OUT = HERE / 'out'
SHA = '4781439443abfb4b8197de03f1bed5b76063c862d014cfe01c5f54d83c9875ee'
DATA = ('.text', '.sdata')
TOPIC = re.compile(rb'coefficien|work.?permit|parachute|prize.?money|television.?money|tv.?money|gate.?receipt|home.?grown|competition.?reputation|league.?reputation|elite.?significant|governing.?body.?endorsement|esc.?slot', re.I)


class Game:
    def __init__(self):
        with DLL.open('rb') as f:
            self.sha = hashlib.file_digest(f, 'sha256').hexdigest()
        if self.sha != SHA:
            raise ValueError('unexpected FM27 build')
        self.pe = pefile.PE(str(DLL), fast_load=True)
        self.base = self.pe.OPTIONAL_HEADER.ImageBase
        self.sections = {s.Name.rstrip(b'\0').decode(): s for s in self.pe.sections}
        self.cs = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)

    def block(self, name):
        assert name in (*DATA, '.xtext')
        s = self.sections[name]
        return s.VirtualAddress, s.get_data()[:s.Misc_VirtualSize]

    def strings(self):
        rows = []
        for name in DATA:
            start, data = self.block(name)
            for m in re.finditer(rb'[ -~]{5,}', data):
                if TOPIC.search(m[0]):
                    rows.append([start + m.start(), m[0].decode()])
        return rows

    def references(self, rows):
        # Vectorized RIP-relative LEA disp32 candidates. Consumers must confirm instruction boundaries.
        start, code = self.block('.xtext')
        targets = np.array([r[0] for r in rows], dtype=np.int64)
        refs = {int(x): [] for x in targets}
        for m in re.finditer(rb'[\x48\x4c]\x8d[\x05\x0d\x15\x1d\x25\x2d\x35\x3d]', code):
            pos = m.start()
            dst = start + pos + 7 + struct.unpack_from('<i', code, pos + 3)[0]
            if dst in refs:
                refs[dst].append(start + pos)
        return refs

    def disasm(self, rva, size):
        sec = self.sections['.xtext']
        if not (sec.VirtualAddress <= rva and rva + size <= sec.VirtualAddress + sec.Misc_VirtualSize):
            raise ValueError('code outside game section')
        return [[i.address, i.bytes.hex(), i.mnemonic, i.op_str] for i in self.cs.disasm(self.pe.get_data(rva, size), rva)]


def save(name, obj):
    OUT.mkdir(exist_ok=True)
    (OUT / name).write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding='utf-8')


if __name__ == '__main__':
    game = Game()
    rows = game.strings()
    refs = game.references(rows)
    save('anchors.json', [{'rva': hex(r), 'text': t, 'lea': list(map(hex, refs[r]))} for r, t in rows])
    print(len(rows), 'strings;', sum(map(len, refs.values())), 'LEA candidates')
