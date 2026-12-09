import pathlib, struct

S = pathlib.Path(r"<steam-lib>/steamapps/common/Football Manager 27/shared/data/sianim/animations")

for n in ["locomotion_official.cat", "locomotion_male.cat"]:
    b = (S / n).read_bytes()
    N = len(b)
    print("==", n, N)
    for i in range(N - 320, N, 16):
        seg = b[i:i + 16]
        print("  %8d %-47s %s" % (i, seg.hex(" "), "".join(chr(c) if 32 <= c < 127 else "." for c in seg)))
