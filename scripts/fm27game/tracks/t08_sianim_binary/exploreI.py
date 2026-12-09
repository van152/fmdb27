import pathlib, struct

S = pathlib.Path(r"<steam-lib>/steamapps/common/Football Manager 27/shared/data/sianim/animations")

def mapfile(n, base, bs=4096, limit=None):
    b = (S / n).read_bytes()
    N = len(b)
    print("==", n, "N", N, "base", base, "payload", N - base)
    print("  %10s %7s %7s %7s %7s %9s" % ("off", "f32_1", "f32_10", "zero", "u16hi", "maxabs"))
    off = base
    rows = []
    while off + bs <= N:
        seg = b[off:off + bs]
        nf = len(seg) // 4
        fl = struct.unpack_from("<%df" % nf, seg, 0)
        f1 = sum(1 for x in fl if -1.0 <= x <= 1.0) / nf
        f10 = sum(1 for x in fl if -10.0 <= x <= 10.0) / nf
        z = seg.count(b"\x00\x00\x00\x00") / nf
        mx = max((abs(x) for x in fl if abs(x) < 1e6), default=0)
        rows.append((off, f1, f10, z, mx))
        off += bs
    for r in rows[:limit] if limit else rows:
        print("  %10d %7.3f %7.3f %7.3f %7s %9.3f" % (r[0], r[1], r[2], r[3], "", r[4]))
    return rows

mapfile("locomotion_official.amd", 28059, 2048)
