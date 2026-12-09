import struct, sys, pathlib, zstandard

FMF_MAGIC = bytes.fromhex("0201666d662e080000")

def layout(data):
    start = 0 if data[:9] == FMF_MAGIC else 8
    assert data[start:start+9] == FMF_MAGIC, data[:16]
    toc = start + 9 + struct.unpack_from("<Q", data, start+9)[0]
    base = start + 9 + struct.unpack_from("<Q", data, start+17)[0]
    d = zstandard.ZstdDecompressor()
    dirb = d.decompressobj().decompress(data[toc+9:])
    rd = Reader(dirb)
    rd.directory()
    return base, rd.entries

class Reader:
    def __init__(self, data):
        self.data = data; self.pos = 0; self.entries = {}
    def _take(self, n):
        v = self.data[self.pos:self.pos+n]; self.pos += n; return v
    def u32(self): return struct.unpack('<I', self._take(4))[0]
    def u64(self): return struct.unpack('<Q', self._take(8))[0]
    def string(self):
        n = self.u32(); return self._take(n).decode('utf-8','replace')
    def directory(self, parent="", depth=0):
        folder = self.string()
        current = parent + folder + "/"
        for _ in range(self.u32()):
            name, ext = self.string(), self.string()
            off, packed, size, _t1, _t2 = struct.unpack('<5Q', self._take(40))
            self.entries[current + name + ext] = (base_const[0] + off, packed, size)
        for _ in range(self.u32()):
            self.directory(current, depth+1)

base_const = [0]

def read_member(data, ent):
    off, packed, size = ent
    d = zstandard.ZstdDecompressor()
    obj = d.decompressobj()
    out = bytearray(); p = off; end = off + packed
    while p < end and not obj.eof:
        out += obj.decompress(data[p:min(p+(1<<20), end)]); p += (1<<20)
    return bytes(out)

if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else r"<game-root>/FootballManager27Pre-GameEditor_0.9.58.0/shared/data/editor.fmf"
    want = sys.argv[2:] if len(sys.argv) > 2 else None
    data = open(path, "rb").read()
    start = 0 if data[:9] == FMF_MAGIC else 8
    base_const[0] = start + 9 + struct.unpack_from("<Q", data, start+17)[0]
    base, entries = layout(data)
    print("entries:", len(entries), file=sys.stderr)
    outdir = pathlib.Path(r"<fm27-db>/scratch/ext3_deep_closure/work/xml")
    outdir.mkdir(parents=True, exist_ok=True)
    n = 0
    for k, ent in entries.items():
        if want and not any(w.lower() in k.lower() for w in want):
            continue
        b = read_member(data, ent)
        name = k.strip('/').replace('/', '__').replace(' ', '_')
        (outdir / name).write_bytes(b)
        n += 1
        print("wrote", name, len(b), file=sys.stderr)
    print("done", n)
