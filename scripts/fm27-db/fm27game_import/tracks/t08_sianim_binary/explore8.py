import pathlib, struct

S = pathlib.Path(r"<steam-lib>/steamapps/common/Football Manager 27/shared/data/sianim/animations")

for n in ["locomotion_male.amd", "locomotion_official.amd", "locomotion_female.amd"]:
    b = (S / n).read_bytes()
    N = len(b)
    cnt = struct.unpack_from("<H", b, 1)[0]
    te = 3 + 11 * cnt
    print("==", n, "N", N, "cnt", cnt, "te", te)
    win = 1 << 16
    print("  window f64-plausible fraction (|x|<1000), 4KB windows:")
    for off in range(0, N, 262144):
        seg = b[off:off + 262144]
        nf = len(seg) // 8
        if nf == 0:
            break
        fl = struct.unpack_from("<%dd" % nf, seg, 0)
        good = sum(1 for x in fl if abs(x) < 1000.0)
        print("   ", off, "f64 plausible %.3f" % (good / nf), seg[:8].hex(" "))
