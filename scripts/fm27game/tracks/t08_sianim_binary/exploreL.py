import pathlib, struct, collections

S = pathlib.Path(r"<steam-lib>/steamapps/common/Football Manager 27/shared/data/sianim/animations")

for n in ["locomotion_official.cat", "locomotion_male.cat", "locomotion_female.cat", "pack.cat"]:
    b = (S / n).read_bytes()
    N = len(b)
    print("==", n, N)
    # scan from end for 8-byte records (u32 off, u32 zero), off in (0, N]
    o = N
    recs = []
    while o - 8 >= 0:
        v1, v2 = struct.unpack_from("<II", b, o - 8)
        if v2 == 0 and 0 < v1 <= N:
            recs.append((o - 8, v1))
            o -= 8
        else:
            break
    recs.reverse()
    print("  8-byte record run at end: len", len(recs), "starts", recs[0][0] if recs else None)
    if recs:
        vals = [v for _, v in recs]
        print("   distinct", len(set(vals)), "min", min(vals), "max", max(vals))
        print("   nondecreasing:", all(vals[i] <= vals[i + 1] for i in range(len(vals) - 1)))
        print("   first 6", recs[:6], "last 6", recs[-6:])
        st = recs[0][0]
        print("   bytes before:", b[st - 32:st].hex(" "))
