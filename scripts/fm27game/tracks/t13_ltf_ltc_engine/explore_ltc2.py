"""T13 exploration v2: corrected .ltc index layout [u32 count][u32 id][u32 offset]*."""
import struct
import sys
from collections import Counter
from pathlib import Path

REPO = Path(r"<fm27game>")
sys.path.insert(0, str(REPO / "lib"))
import fm27_config as cfg
from w2_02_containers import decompress_region, parse_directory_tree, flatten_files

SRC = cfg.GAME_DIR / "data" / "game_simulation"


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
    while pos < len(frame):
        plain, consumed = decompress_region(frame[pos:])
        out.extend(plain)
        pos += consumed
    return bytes(out)


def parse(plain):
    data_size, flags = struct.unpack_from("<II", plain, 8)
    name_len = struct.unpack_from("<I", plain, 16)[0]
    name = plain[20:20 + name_len].decode("utf-8")
    idx = 8 + data_size
    count = struct.unpack_from("<I", plain, idx)[0]
    entries = []
    for j in range(count):
        sid, off = struct.unpack_from("<II", plain, idx + 4 + j * 8)
        entries.append((sid, off))
    end = idx + 4 + count * 8
    return name, data_size, flags, idx, count, entries, end


def main():
    raw, base, members = load_members()
    m = next(x for x in members if x["path"] == "languages/english.ltc")
    plain = inflate(raw, base, m)
    name, data_size, flags, idx, count, entries, end = parse(plain)
    print(f"name={name} count={count} idx={idx} end={end} total={len(plain)} trailing={plain[end:].hex()}")
    print("data region first u32:", struct.unpack_from("<I", plain, 20 + len(name.encode()))[0])

    tags = Counter(sid >> 28 for sid, off in entries)
    print("id tag distribution:", dict(tags))
    low = [sid & 0xFFFFFFF for sid, off in entries]
    dup = Counter(low)
    dups = {k: v for k, v in dup.items() if v > 1}
    print("unique low28 ids:", len(dup), "dup ids:", len(dups), "sample dups:", list(dups.items())[:10])
    print("low ids sorted:", low == sorted(low))
    offs = [off & 0x7FFFFFFF for sid, off in entries]
    print("offset high-bit count:", sum(1 for off in offs if off & 0x80000000))
    print("offsets sorted:", offs == sorted(offs))

    # decode strings: record at off+8: [u8 flag][u32 len][data]
    flagvals = Counter()
    bad = 0
    strings = {}
    for sid, off in entries:
        p = (off & 0x7FFFFFFF) + 8
        fl = plain[p]
        ln = struct.unpack_from("<I", plain, p + 1)[0]
        flagvals[fl] += 1
        try:
            text = plain[p + 5:p + 5 + ln].decode("utf-8")
        except Exception:
            bad += 1
            text = None
        strings.setdefault(sid & 0xFFFFFFF, []).append((sid >> 28, off >> 31, fl, text))
    print("record flag values:", flagvals.most_common(10), "bad utf8:", bad)

    for kid in (227312, 227313, 227314, 233216, 233217, 233255, 276530, 234177, 233358):
        print(kid, strings.get(kid))

    # duplicates: what distinguishes them?
    shown = 0
    for kid, lst in strings.items():
        if len(lst) > 1 and shown < 8:
            print("DUP", kid, lst)
            shown += 1

    # high-bit offset examples
    hb = [(sid, off) for sid, off in entries if off & 0x80000000][:6]
    for sid, off in hb:
        p = (off & 0x7FFFFFFF) + 8
        ln = struct.unpack_from("<I", plain, p + 1)[0]
        print("HIBIT", hex(sid), plain[p + 5:p + 5 + ln][:120])

    # record size accounting: walk data region sequentially
    p = 20 + len(name.encode()) + 4
    n = 0
    flc = Counter()
    while p < idx:
        fl = plain[p]
        ln = struct.unpack_from("<I", plain, p + 1)[0]
        flc[fl] += 1
        p += 5 + ln
        n += 1
    print("sequential records:", n, "end==idx:", p == idx, "flags:", flc.most_common(6))


if __name__ == "__main__":
    main()