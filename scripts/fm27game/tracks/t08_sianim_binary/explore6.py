import pathlib, struct

S = pathlib.Path(r"<steam-lib>/steamapps/common/Football Manager 27/shared/data/sianim/animations")

for n in ["locomotion_male.amd", "locomotion_female.amd", "locomotion_official.amd"]:
    b = (S / n).read_bytes()
    N = len(b)
    cnt = struct.unpack_from("<H", b, 1)[0]
    a0, b0 = struct.unpack_from("<II", b, 3)
    print("==", n, "N", N, "cnt", cnt, "hdr pair", a0, b0, "diff", b0 - a0)
    recs = []
    for i in range(cnt):
        o = 11 + 11 * i
        tag = struct.unpack_from("<H", b, o)[0]
        pad = b[o + 2]
        a, bb = struct.unpack_from("<II", b, o + 3)
        recs.append((o, tag, pad, a, bb))
    print("   last 6 recs:", recs[-6:])
    print("   table end (11+11*cnt)", 11 + 11 * cnt, "payload start candidates")
    for off in range(11 + 11 * cnt - 4, 11 + 11 * cnt + 9):
        nf = (N - off) // 4
        fl = struct.unpack_from("<%df" % min(nf, 4000), b, off)
        good = sum(1 for x in fl if abs(x) < 4.0)
        print("     off", off, "plausible", good, "/", len(fl), [round(x, 4) for x in fl[:6]])
