import pathlib, struct

S = pathlib.Path(r"<steam-lib>/steamapps/common/Football Manager 27/shared/data/sianim/animations")

for n in ["locomotion_male.amd", "locomotion_female.amd", "locomotion_official.amd"]:
    b = (S / n).read_bytes()
    N = len(b)
    cnt = struct.unpack_from("<H", b, 1)[0]
    te = 3 + 11 * cnt
    dup = struct.unpack_from("<H", b, te)[0]
    extra = struct.unpack_from("<f", b, te + 2)[0]
    pstart = te + 6
    nblk = (N - pstart) // 84
    print("==", n)
    print("  count@1", cnt, "table_end", te, "dup_count", dup, "extra_f32", round(extra, 6), "payload_start", pstart, "blocks84", nblk, "rem", (N - pstart) % 84)
    # check index2 == 0 for first 5000 blocks
    fl = struct.unpack_from("<%df" % (min(N - pstart, 84 * 5000) // 4), b, pstart)
    bad = [i for i in range(5000) if fl[i * 21 + 2] != 0.0]
    print("  blocks with col2 != 0 among first 5000:", len(bad), bad[:10])
