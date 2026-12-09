import pathlib, struct, re, collections

S = pathlib.Path(r"<steam-lib>/steamapps/common/Football Manager 27/shared/data/sianim/animations")

MAGICS = {
    "zlib-78 9c": b"\x78\x9c", "zlib-78 01": b"\x78\x01", "zlib-78 da": b"\x78\xda",
    "zstd": b"\x28\xb5\x2f\xfd", "lz4frame": b"\x04\x22\x4d\x18", "lzma": b"\x5d\x00\x00",
    "gzip": b"\x1f\x8b\x08", "bzip2": b"BZh", "lz4block?": b"\x00\x00\x00\x00",
}

for n in ["locomotion_male.amd", "locomotion_female.amd", "locomotion_official.amd",
          "pack.cat", "locomotion_male.cat", "locomotion_official.cat", "locomotion_female.cat"]:
    b = (S / n).read_bytes()
    N = len(b)
    print("==", n, N)
    for k, m in MAGICS.items():
        if k == "lz4block?":
            continue
        c = b.count(m)
        print("   ", k, c, b.find(m))
    # zero fraction per 1MB
    print("   zero-frac & entropy per 1MB:")
    import math
    for off in range(0, N, 1048576):
        seg = b[off:off + 1048576]
        z = seg.count(0) / len(seg)
        cnt = collections.Counter(seg)
        H = -sum((v / len(seg)) * math.log2(v / len(seg)) for v in cnt.values())
        print("     %9d zero=%.3f H=%.2f" % (off, z, H))
