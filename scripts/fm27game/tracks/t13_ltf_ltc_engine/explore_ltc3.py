"""T13 exploration v3: offset high-bit semantics, chinese header, LTF anomalies, mappings."""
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


def parse_ltc(plain):
    data_size, flags = struct.unpack_from("<II", plain, 8)
    name_len = struct.unpack_from("<I", plain, 16)[0]
    name = plain[20:20 + name_len].decode("utf-8")
    idx = 8 + data_size
    count = struct.unpack_from("<I", plain, idx)[0]
    entries = [struct.unpack_from("<II", plain, idx + 4 + j * 8) for j in range(count)]
    ver = struct.unpack_from("<I", plain, 20 + name_len)[0]
    return name, ver, flags, idx, count, entries


def main():
    raw, base, members = load_members()
    men = next(x for x in members if x["path"] == "languages/english.ltc")
    plain = inflate(raw, base, men)
    name, ver, flags, idx, count, entries = parse_ltc(plain)

    def text_of(off):
        p = (off & 0x7FFFFFFF) + 8
        ln = struct.unpack_from("<I", plain, p + 1)[0]
        return plain[p + 5:p + 5 + ln].decode("utf-8")

    hb = [(sid, off) for sid, off in entries if off & 0x80000000]
    print("english high-bit entries:", len(hb))
    tok = sum(1 for sid, off in hb if "[%" in text_of(off))
    print("  with [% tokens:", tok)
    lens = Counter(len(text_of(off)) // 16 for sid, off in hb)
    print("  len buckets(//16):", sorted(lens.items())[:12])
    tags = Counter(sid >> 28 for sid, off in hb)
    print("  tags:", dict(tags))

    # primary id mapping
    mp = next(x for x in members if x["path"] == "languages/primary_id_mapping.txt")
    mtext = inflate(raw, base, mp).decode("utf-8")
    pairs = [tuple(map(int, line.split(","))) for line in mtext.splitlines() if line.strip()]
    print("primary mapping pairs:", len(pairs), "first:", pairs[:3])
    prim_keys = set(k for _, k in pairs)
    hb_keys = set(sid & 0xFFFFFFF for sid, off in hb)
    print("hb keys in primary mapping:", len(hb_keys & prim_keys), "/", len(hb_keys))
    all_keys = set(sid & 0xFFFFFFF for sid, off in entries)
    print("primary keys subset of ltc keys:", prim_keys <= all_keys, "primary count:", len(prim_keys))

    # preload.ltp
    pp = next(x for x in members if x["path"] == "languages/preload.ltp")
    pplain = inflate(raw, base, pp)
    print("preload magic:", pplain[:8].hex(), "size:", len(pplain))
    a, b, c = struct.unpack_from("<III", pplain, 8)
    print("preload u32s:", a, b, c)
    # pairs after 20?
    n = (len(pplain) - 20) // 8
    pr = [struct.unpack_from("<II", pplain, 20 + j * 8) for j in range(n)]
    print("preload pairs:", n, "first:", pr[:5], "last:", pr[-3:])
    print("preload second fields sequential:", [x[1] for x in pr] == list(range(1, n + 1)))
    pre_keys = set(x[0] for x in pr)
    print("preload first fields in ltc keys:", len(pre_keys & all_keys), "/", len(pre_keys))
    print("preload first fields in primary keys:", len(pre_keys & prim_keys))
    print("hb keys == preload keys?", hb_keys == pre_keys, "hb&preload:", len(hb_keys & pre_keys))

    # secondary mapping + thankyou
    sm = next(x for x in members if x["path"] == "languages/secondary_id_mapping.txt")
    stext = inflate(raw, base, sm).decode("utf-8")
    slines = stext.splitlines()
    print("secondary lines:", len(slines), "first:", slines[:3])
    ty = next(x for x in members if x["path"] == "languages/thankyou_messages.txt")
    ttext = inflate(raw, base, ty).decode("utf-8-sig")
    tlines = ttext.splitlines()
    print("thankyou lines:", len(tlines), "first:", tlines[:2])

    # chinese + french + arabic headers
    for lang in ("chinese", "french", "arabic", "german"):
        mm = next(x for x in members if x["path"] == f"languages/{lang}.ltc")
        pl = inflate(raw, base, mm)
        nm, vr, fl, ix, ct, ent = parse_ltc(pl)
        hbc = sum(1 for sid, off in ent if off & 0x80000000)
        tg = Counter(sid >> 28 for sid, off in ent)
        low = [sid & 0xFFFFFFF for sid, off in ent]
        print(f"{lang}: name={nm!r} ver={vr} flags={fl} count={ct} hb={hbc} tags={dict(tg)} sorted={low == sorted(low)} trailing={pl[ix+4+ct*8:].hex()}")
        del pl

    # zstd frame header of english first frame
    frame = raw[base + men["offset"]:base + men["offset"] + 64]
    print("english first frame head:", frame[:24].hex())


if __name__ == "__main__":
    main()