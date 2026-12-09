import pathlib, struct

S = pathlib.Path(r"<steam-lib>/steamapps/common/Football Manager 27/shared/data/sianim/animations")

for n in ["locomotion_male.amd", "locomotion_female.amd", "locomotion_official.amd"]:
    b = (S / n).read_bytes()
    N = len(b)
    cnt = struct.unpack_from("<H", b, 1)[0]
    print("==", n, "N", N, "cnt", cnt)
    print("  header3", b[:3].hex(" "))
    ents = []
    ok = True
    for i in range(cnt):
        o = 3 + 11 * i
        a, bb = struct.unpack_from("<II", b, o)
        tag = struct.unpack_from("<H", b, o + 8)[0]
        fl = b[o + 10]
        ents.append((a, bb, tag, fl))
    print("  last 4:", ents[-4:])
    print("  table end", 3 + 11 * cnt, "next bytes", b[3 + 11 * cnt:3 + 11 * cnt + 16].hex(" "))
    A = [e[0] for e in ents]
    B = [e[1] for e in ents]
    print("  A mono nondecreasing:", all(A[i] <= A[i + 1] for i in range(cnt - 1)),
          "breaks", [i for i in range(cnt - 1) if A[i] > A[i + 1]][:6])
    print("  A range", min(A), max(A), "B range", min(B), max(B))
    print("  A[i+1]==B[i] count", sum(1 for i in range(cnt - 1) if A[i + 1] == B[i]), "/", cnt - 1)
    print("  tags", sorted(set(e[2] for e in ents))[:12], "flags", sorted(set(e[3] for e in ents)))
