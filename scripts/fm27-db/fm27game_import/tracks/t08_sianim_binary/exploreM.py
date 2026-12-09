import pathlib, struct, collections

S = pathlib.Path(r"<steam-lib>/steamapps/common/Football Manager 27/shared/data/sianim/animations")

for n in ["locomotion_official.cat", "locomotion_male.cat", "locomotion_female.cat", "pack.cat"]:
    b = (S / n).read_bytes()
    N = len(b)
    print("==", n, N)
    for stride in (9, 10, 12, 13, 16):
        o = N
        recs = []
        while o - stride >= 0:
            v1 = struct.unpack_from("<I", b, o - stride)[0]
            mid = b[o - stride + 4:o - 1]
            if 0 < v1 <= N and mid == b"\x00" * (stride - 5):
                recs.append((o - stride, v1, b[o - 1]))
                o -= stride
            else:
                break
        recs.reverse()
        if recs:
            vals = [r[1] for r in recs]
            print("  stride", stride, "len", len(recs), "start", recs[0][0],
                  "distinct", len(set(vals)), "mono", all(vals[i] <= vals[i + 1] for i in range(len(vals) - 1)),
                  "minmax", (min(vals), max(vals)), "lastbytes", collections.Counter(r[2] for r in recs).most_common(4))
            print("    first", recs[:4], "last", recs[-4:])
