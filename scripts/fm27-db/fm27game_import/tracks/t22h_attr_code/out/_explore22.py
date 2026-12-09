import sys, struct
sys.path.insert(0, r'<work-root>/tools/python')

EXE = r'<game-root>/FootballManager27Pre-GameEditor_0.9.58.0/editor.exe'
d = open(EXE, 'rb').read()
BASE = 0x140000000
SECS = [(0x1000, 0x400, 0x1b22000), (0x1b23000, 0x1b22400, 0x4de000),
        (0x21aa000, 0x2100a00, 0xb7000), (0x228a000, 0x21e0a00, 0xf85800)]


def va_of(off):
    for sva, soff, ssz in SECS:
        if soff <= off < soff + ssz:
            return sva + off - soff
    return None


for pat in (b'Off The Ball', b'Off_The_Ball', b'Determination', b'Versatility', b'Pace\x00'):
    idx = 0
    hits = []
    while True:
        i = d.find(pat, idx)
        if i < 0:
            break
        hits.append(va_of(i))
        idx = i + 1
    print(pat, len(hits), [hex(h) for h in hits[:8]])
