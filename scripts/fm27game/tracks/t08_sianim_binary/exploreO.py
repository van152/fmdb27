import pathlib, struct, collections

S = pathlib.Path(r"<steam-lib>/steamapps/common/Football Manager 27/shared/data/sianim/animations")

for n in ["locomotion_male.cat", "locomotion_official.cat", "locomotion_female.cat", "pack.cat"]:
    b = (S / n).read_bytes()
    N = len(b)
    print("==", n, N)
    # sliding 8-byte periodic run detection: find the earliest offset from which
    # b[o:o+8] repeats b[o+8:o+16] for a long run
    best = (0, None)
    o = N - 16
    run = 0
    while o >= 0:
        if b[o:o + 8] == b[o + 8:o + 16]:
            run += 1
        else:
            if run > best[0]:
                best = (run, o + 8)
            run = 0
        o -= 1
    if run > best[0]:
        best = (run, 0)
    print("   longest 8-byte periodic run:", best[0], "ending/starting at", best[1])
    if best[1]:
        st = best[1]
        print("   period pattern:", b[st:st + 8].hex(" "))
        print("   bytes before:", b[st - 24:st].hex(" "))
