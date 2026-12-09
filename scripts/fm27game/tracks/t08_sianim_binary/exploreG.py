import pathlib, struct, collections

S = pathlib.Path(r"<steam-lib>/steamapps/common/Football Manager 27/shared/data/sianim/animations")

for n in ["locomotion_male.amd", "locomotion_female.amd", "locomotion_official.amd"]:
    b = (S / n).read_bytes()
    N = len(b)
    cnt = struct.unpack_from("<H", b, 1)[0]
    recs = []
    for i in range(cnt):
        o = 3 + 11 * i
        a, bb = struct.unpack_from("<II", b, o)
        x = struct.unpack_from("<H", b, o + 8)[0]
        y = b[o + 10]
        recs.append((a, bb, x, y))
    hdr = 9 + 11 * cnt
    print("==", n, "N", N, "cnt", cnt, "hdr", hdr, "payload", N - hdr)
    print("  rec0..5", recs[:6])
    print("  rec[-3:]", recs[-3:])
    A = [r[0] for r in recs]
    B = [r[1] for r in recs]
    print("  A min/max", min(A), max(A), " B min/max", min(B), max(B))
    print("  A nondecr:", all(A[i] <= A[i + 1] for i in range(cnt - 1)),
          "breaks", [i for i in range(cnt - 1) if A[i] > A[i + 1]])
    print("  contiguous b[i]==a[i+1]:", sum(1 for i in range(cnt - 1) if B[i] == A[i + 1]))
    print("  sum(b-a)", sum(B[i] - A[i] for i in range(cnt)))
    print("  tag seq (first 40 uniq runs):", end=" ")
    runs = []
    for i, r in enumerate(recs):
        if not runs or runs[-1][0] != r[2]:
            runs.append([r[2], 1, i])
        else:
            runs[-1][1] += 1
    print(len(runs), runs[:12])
    print("  y bytes:", collections.Counter(r[3] for r in recs).most_common(5))
    # are A values multiples of something?
    import math
    g = 0
    for i in range(cnt - 1):
        g = math.gcd(g, abs(A[i + 1] - A[i]))
    print("  gcd of consecutive A deltas:", g)
    print("  A mod 4 distribution:", collections.Counter(a % 4 for a in A).most_common(4))
