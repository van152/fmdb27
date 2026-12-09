import pathlib, struct, collections

S = pathlib.Path(r"<steam-lib>/steamapps/common/Football Manager 27/shared/data/sianim/animations")

for n in ["locomotion_male.amd", "locomotion_female.amd", "locomotion_official.amd"]:
    b = (S / n).read_bytes()
    N = len(b)
    cnt = struct.unpack_from("<H", b, 1)[0]
    te = 3 + 11 * cnt
    print("==", n, "cnt", cnt, "te", te)
    # find zero u32 (0.0f) positions in the first 300000 bytes after te, as absolute offsets
    zs = []
    for o in range(te, min(N, te + 300000), 4):
        if b[o:o + 4] == b"\x00\x00\x00\x00":
            zs.append(o)
    print("  zero f32 count in window", len(zs))
    d = [zs[i + 1] - zs[i] for i in range(len(zs) - 1)]
    print("  gaps", collections.Counter(d).most_common(6))
    print("  first zs mod 84:", [(z - te) % 84 for z in zs[:12]])
