import pathlib, struct, math

S = pathlib.Path(r"<steam-lib>/steamapps/common/Football Manager 27/shared/data/sianim/animations")

for n in ["locomotion_male.amd", "locomotion_female.amd", "locomotion_official.amd"]:
    b = (S / n).read_bytes()
    N = len(b)
    cnt = struct.unpack_from("<H", b, 1)[0]
    te = 11 + cnt * 11
    print("==", n, "N", N, "cnt", cnt, "table_end", te)
    print("  table tail hex:", b[te - 44:te].hex(" "))
    print("  payload head:", b[te:te + 40].hex(" "))
    print("  file tail:", b[N - 48:].hex(" "))
    # float stats of payload
    import array
    nf = (N - te) // 4
    fl = struct.unpack_from("<%df" % nf, b, te)
    ok = [x for x in fl if abs(x) < 100 and x == x]
    print("  payload f32 count", nf, "trailing bytes", (N - te) % 4, "finite/plausible", len(ok))
    print("  first 12 f32", [round(x, 5) for x in fl[:12]])
    print("  last 12 f32", [round(x, 5) for x in fl[-12:]])
