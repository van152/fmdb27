import pathlib, struct

S = pathlib.Path(r"<steam-lib>/steamapps/common/Football Manager 27/shared/data/sianim/animations")
b = (S / "locomotion_male.cat").read_bytes()
N = len(b)
for i in range(35440900, N, 4):
    seg = b[i:i + 4]
    v = struct.unpack_from("<I", b, i)[0]
    print("%9d  %-12s %10d %s" % (i, seg.hex(" "), v, "".join(chr(c) if 32 <= c < 127 else "." for c in seg)))
