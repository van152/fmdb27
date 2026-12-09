import pathlib, struct, collections

S = pathlib.Path(r"<steam-lib>/steamapps/common/Football Manager 27/shared/data/sianim/animations")

for n in ["locomotion_male.cat", "locomotion_official.cat", "locomotion_female.cat"]:
    b = (S / n).read_bytes()
    N = len(b)
    print("==", n, N)
    # find longest run of 8-byte records with second u32 == 0
    best = []
    for start_par in range(8):
        run = 0
        for o in range(N - 8 - start_par, -1, -8):
            v2 = struct.unpack_from("<I", b, o + 4)[0]
            if v2 == 0:
                run += 1
            else:
                if run > 3:
                    best.append((run, o + 8))
                run = 0
        if run > 3:
            best.append((run, 0))
    best.sort(reverse=True)
    print("  longest zero-second-u32 runs:", best[:5])
    if best:
        run, st = best[0]
        firstvals = [struct.unpack_from("<I", b, st + 8 * i)[0] for i in range(min(run, 12))]
        setv = collections.Counter(struct.unpack_from("<I", b, st + 8 * i)[0] for i in range(run))
        print("  run start", st, "len", run, "first", firstvals, "distinct", len(setv), setv.most_common(5))
        print("  bytes before run:", b[st - 48:st].hex(" "))
