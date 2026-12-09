import pathlib, struct

S = pathlib.Path(r"<steam-lib>/steamapps/common/Football Manager 27/shared/data/sianim/animations")

for n in ["locomotion_male.amd", "locomotion_female.amd", "locomotion_official.amd"]:
    b = (S / n).read_bytes()
    N = len(b)
    cnt = struct.unpack_from("<H", b, 1)[0]
    te = 3 + 11 * cnt
    recs = []
    for i in range(cnt):
        o = 3 + 11 * i
        a, bb = struct.unpack_from("<II", b, o)
        tag = struct.unpack_from("<H", b, o + 8)[0]
        recs.append((a, bb, tag))
    tot = sum(bb - a for a, bb, _ in recs)
    payload = N - te
    print("==", n, "N", N, "cnt", cnt, "te", te, "payload", payload, "sum(b-a)", tot)
    for S2 in (4, 8, 12, 16, 20, 24, 28, 32, 36, 40, 44, 48, 52, 56, 60, 64, 68, 72, 76, 80, 84, 88, 92, 96, 100, 104, 108, 112, 128, 144, 168, 172):
        if abs(tot * S2 - payload) < payload * 0.02:
            print("   MATCH stride", S2, "tot*S", tot * S2, "payload", payload)
    # also try: payload/ tot
    print("   payload/tot = %.5f" % (payload / tot))
    print("   max_b", max(r[1] for r in recs), "max_a", max(r[0] for r in recs))
