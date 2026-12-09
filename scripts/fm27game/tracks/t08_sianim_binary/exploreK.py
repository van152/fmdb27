import pathlib, struct, zlib, sys

S = pathlib.Path(r"<steam-lib>/steamapps/common/Football Manager 27/shared/data/sianim/animations")
b = (S / "locomotion_official.cat").read_bytes()

def try_deflate(data, off, wbits):
    d = zlib.decompressobj(wbits)
    try:
        out = d.decompress(data[off:off + 400000])
    except Exception as e:
        return ("ERR", str(e)[:80])
    return ("OK", len(out), out[:32].hex(" "), d.eof, d.unused_data[:4].hex(" "))

for off in (4, 8, 12, 16, 20):
    for wb in (-15, 15, 31, 47):
        print(off, wb, try_deflate(b, off, wb))

def lz4_block(src, maxout=1 << 22):
    i = 0
    out = bytearray()
    n = len(src)
    while i < n:
        tok = src[i]; i += 1
        ll = tok >> 4
        if ll == 15:
            while True:
                if i >= n: raise ValueError("eof lit")
                c = src[i]; i += 1; ll += c
                if c != 255: break
        out += src[i:i + ll]; i += ll
        if i >= n: break
        if i + 2 > n: raise ValueError("eof off")
        off = src[i] | (src[i + 1] << 8); i += 2
        if off == 0: raise ValueError("zero off at %d" % i)
        ml = tok & 15
        if ml == 15:
            while True:
                if i >= n: raise ValueError("eof ml")
                c = src[i]; i += 1; ml += c
                if c != 255: break
        ml += 4
        if off > len(out): raise ValueError("bad off %d>%d at %d" % (off, len(out), i))
        st = len(out) - off
        for k in range(ml):
            out.append(out[st + k])
        if len(out) > maxout: raise ValueError("maxout")
    return out

for off in (4, 8, 12):
    try:
        out = lz4_block(b[off:off + 200000], 1 << 20)
        print("lz4 off", off, "OK", len(out), out[:32].hex(" "))
    except Exception as e:
        print("lz4 off", off, "ERR", str(e)[:60])
