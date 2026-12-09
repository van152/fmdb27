import pathlib, struct, math

S = pathlib.Path(r"<steam-lib>/steamapps/common/Football Manager 27/shared/data/sianim/animations")

for n in ["locomotion_male.amd", "locomotion_female.amd", "locomotion_official.amd"]:
    b = (S / n).read_bytes()
    N = len(b)
    cnt = struct.unpack_from("<H", b, 1)[0]
    te = 3 + 11 * cnt
    print("==", n, "cnt", cnt, "te", te)
    for phase in range(4):
        st = te + phase
        nf = (N - st) // 4
        nf = min(nf, 300000)
        fl = struct.unpack_from("<%df" % nf, b, st)
        good = sum(1 for x in fl if -1.5 <= x <= 1.5)
        nan = sum(1 for x in fl if x != x)
        print("   phase %d st %d plausible %.4f nan %d" % (phase, st, good / nf, nan))
    # quaternion test on phase with best plausibility
    for phase in range(4):
        st = te + phase
        nf = min((N - st) // 4, 40000)
        fl = struct.unpack_from("<%df" % nf, b, st)
        if phase != 0:
            continue
        print("   first 32 floats:", ["%.4f" % x for x in fl[:32]])
        # 4-tuple norms
        for q in range(6):
            t = fl[q * 4:q * 4 + 4]
            print("     quad", q, ["%.4f" % x for x in t], "norm %.4f" % math.sqrt(sum(x * x for x in t)))
