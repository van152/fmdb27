"""T13 exploration: full english.ltc decode, record layout, index order, flags."""
import struct
import sys
from collections import Counter
from pathlib import Path

REPO = Path(r"<fm27game>")
sys.path.insert(0, str(REPO / "lib"))
import fm27_config as cfg
from w2_02_containers import decompress_region, parse_directory_tree, flatten_files

SRC = cfg.GAME_DIR / "data" / "game_simulation"
LANG_MAGIC = bytes.fromhex("030163746c2e1000")


def load_members():
    raw = (SRC / "languages.fmf").read_bytes()
    x1, x2 = struct.unpack_from("<QQ", raw, 9)
    toc, base = 9 + x1, 9 + x2
    dir_data, _ = decompress_region(raw[toc + 9:])
    tree, _ = parse_directory_tree(dir_data)
    return raw, base, list(flatten_files(tree))


def inflate(raw, base, m):
    frame = memoryview(raw)[base + m["offset"]:base + m["offset"] + m["packed_size"]]
    out = bytearray()
    pos = 0
    nf = 0
    sizes = Counter()
    while pos < len(frame):
        plain, consumed = decompress_region(frame[pos:])
        sizes[len(plain)] += 1
        out.extend(plain)
        pos += consumed
        nf += 1
    return bytes(out), nf, sizes


def main():
    raw, base, members = load_members()
    m = next(x for x in members if x["path"] == "languages/english.ltc")
    plain, nf, sizes = inflate(raw, base, m)
    print("english plain:", len(plain), "frames:", nf, "frame plain sizes:", sizes.most_common(5))
    data_size, flags = struct.unpack_from("<II", plain, 8)
    name_len = struct.unpack_from("<I", plain, 16)[0]
    name = plain[20:20 + name_len].decode("utf-8")
    idx_start = 8 + data_size
    print(f"data_size={data_size} flags={flags} name={name!r} idx_start={idx_start} data_region_start={20+name_len}")

    # scan index
    entries = []
    pos = idx_start
    while pos + 8 <= len(plain):
        off, sid = struct.unpack_from("<II", plain, pos)
        if (off & 0x7fffffff) >= idx_start or sid == 0:
            break
        entries.append((off, sid))
        pos += 8
    print("index entries:", len(entries), "index_end:", pos, "trailing:", plain[pos:].hex())
    ids = [e[1] for e in entries]
    print("ids sorted:", ids == sorted(ids), "unique:", len(set(ids)), "min:", min(ids), "max:", max(ids))
    hibit = Counter(1 if e[0] & 0x80000000 else 0 for e in entries)
    print("offset high-bit distribution:", dict(hibit))
    offs = [e[0] & 0x7fffffff for e in entries]
    print("offsets sorted:", offs == sorted(offs), "min off:", min(offs), "max off:", max(offs))

    # dump raw records for sample ids
    by_id = {sid: off for off, sid in entries}
    for sid in (227312, 227313, 233216, 233217, 233255, 276530, 234177):
        off = by_id.get(sid)
        if off is None:
            print(sid, "MISSING")
            continue
        p = off & 0x7fffffff
        rec = plain[p:p + 60]
        ln = struct.unpack_from("<I", plain, p + 9)[0]
        text = plain[p + 13:p + 13 + ln]
        print(f"id={sid} off={p} hibit={off>>31} prefix9={plain[p:p+9].hex()} len={ln} text={text[:200]!r}")

    # what is in the 9-byte prefix across all entries?
    # hypothesis: [u32 hash][u32 id][u8 kind]
    match_id = 0
    kind_bytes = Counter()
    first_field = []
    for off, sid in entries[:20000]:
        p = off & 0x7fffffff
        a, b = struct.unpack_from("<II", plain, p)
        k = plain[p + 8]
        kind_bytes[k] += 1
        if b == sid:
            match_id += 1
        first_field.append(a)
    print("prefix u32#2 == id:", match_id, "/20000; byte8 values:", kind_bytes.most_common(10))
    print("first u32 samples:", [hex(x) for x in first_field[:8]])

    # check gaps between consecutive string records: rec size = 13 + len? alignment?
    gaps = Counter()
    so = sorted(set(offs))
    for i in range(min(len(so) - 1, 50000)):
        p = so[i]
        ln = struct.unpack_from("<I", plain, p + 9)[0]
        gaps[so[i + 1] - (p + 13 + ln)] += 1
    print("gap after [9+len+data]:", gaps.most_common(8))

    # zero-length strings
    zl = [(off, sid) for off, sid in entries if struct.unpack_from("<I", plain, (off & 0x7fffffff) + 9)[0] == 0]
    print("zero-len entries:", len(zl), zl[:5])
    # high-bit examples
    hb = [(off, sid) for off, sid in entries if off & 0x80000000][:5]
    for off, sid in hb:
        p = off & 0x7fffffff
        ln = struct.unpack_from("<I", plain, p + 9)[0]
        print("HIBIT", sid, plain[p + 13:p + 13 + ln][:150])


if __name__ == "__main__":
    main()