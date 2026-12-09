"""T13 exploration: LTF neutral text vs english.ltc tag-1 alignment."""
import re
import struct
import sys
from collections import Counter
from pathlib import Path

REPO = Path(r"<fm27game>")
sys.path.insert(0, str(REPO / "lib"))
import fm27_config as cfg
from w2_02_containers import decompress_region, parse_directory_tree, flatten_files

SRC = cfg.GAME_DIR / "data" / "game_simulation"
LTF = REPO / "tracks/t13_ltf_ltc_engine/example_zip_extracted/example#2.ltf"
KEY_RE = re.compile(r"^KEY-(\d+)(-[MFAB]+)?: ?(.*)$")
COMMENT_RE = re.compile(r"\[COMMENT[A-Z_]*[: ].*\]$")
NOTE_RE = re.compile(r"\[(?!%)[^\[\]]+\]$")


def strip_notes(t):
    t = COMMENT_RE.sub("", t)
    while True:
        t2 = NOTE_RE.sub("", t)
        if t2 == t:
            return t
        t = t2


def parse_ltf():
    entries = {}
    cur = None
    curmask = None
    header = {}
    with LTF.open("r", encoding="utf-8-sig", newline="") as f:
        first = True
        for raw in f:
            line = raw.rstrip("\r\n")
            if first:
                first = False
                continue  # '# Language Text File...' comment
            if not line:
                cur = None
                continue
            if line.startswith(("LANGNAME:", "GENDERS:", "BASESTRINGS:")):
                k, v = line.split(":", 1)
                header[k] = v.strip()
                continue
            m = KEY_RE.match(line)
            if m:
                kid = int(m.group(1))
                mask = m.group(2)[1:] if m.group(2) else ""
                text = m.group(3)
                cur = (kid, mask)
                e = entries.setdefault(kid, {"neutral": None, "variants": {}, "comment": None})
                if mask == "":
                    e["neutral"] = text
                else:
                    e["variants"][mask] = text
                continue
            if line.startswith("STR-"):
                continue
            # continuation line
            if cur:
                kid, mask = cur
                e = entries[kid]
                if mask == "":
                    e["neutral"] += "\n" + line
                else:
                    e["variants"][mask] += "\n" + line
    for e in entries.values():
        t = e["neutral"]
        if t is not None:
            cm = COMMENT_RE.search(t)
            if cm:
                e["comment"] = cm.group(0)
            e["neutral"] = strip_notes(t)
        e["variants"] = {k: strip_notes(v) for k, v in e["variants"].items()}
    return header, entries


def unescape(t):
    return t.replace("\\n", "\n").replace('\\"', '"').replace("\\'", "'")


def main():
    header, entries = parse_ltf()
    for e in entries.values():
        if e["neutral"] is not None:
            e["neutral"] = unescape(e["neutral"])
        e["variants"] = {k: unescape(v) for k, v in e["variants"].items()}
    print("header:", header, "keys:", len(entries))
    multi = sum(1 for e in entries.values() if "\n" in (e["neutral"] or ""))
    print("neutral multi-line:", multi)
    nv = Counter(len(e["variants"]) for e in entries.values())
    print("variant counts:", dict(sorted(nv.items())))

    raw = (SRC / "languages.fmf").read_bytes()
    x1, x2 = struct.unpack_from("<QQ", raw, 9)
    toc, base = 9 + x1, 9 + x2
    dd, _ = decompress_region(raw[toc + 9:])
    tree, _ = parse_directory_tree(dd)
    members = list(flatten_files(tree))
    m = next(x for x in members if x["path"] == "languages/english.ltc")
    frame = memoryview(raw)[base + m["offset"]:base + m["offset"] + m["packed_size"]]
    out = bytearray()
    pos = 0
    while pos < len(frame):
        pl, c = decompress_region(frame[pos:])
        out.extend(pl)
        pos += c
    pl = bytes(out)
    ds = struct.unpack_from("<I", pl, 8)[0]
    idx = 8 + ds
    ct = struct.unpack_from("<I", pl, idx)[0]
    ltc = {}
    for j in range(ct):
        sid, off = struct.unpack_from("<II", pl, idx + 4 + j * 8)
        if sid >> 28 != 1:
            continue
        p = (off & 0x7FFFFFFF) + 8
        ln = struct.unpack_from("<I", pl, p + 1)[0]
        ltc[sid & 0xFFFFFFF] = pl[p + 5:p + 5 + ln].decode("utf-8")
    print("ltc tag1 keys:", len(ltc))
    ltf_keys = set(entries)
    ltc_keys = set(ltc)
    print("ltf-only keys:", len(ltf_keys - ltc_keys), sorted(ltf_keys - ltc_keys)[:10])
    print("ltc-only keys:", len(ltc_keys - ltf_keys), sorted(ltc_keys - ltf_keys)[:10])
    match = 0
    mismatch = []
    for kid in ltf_keys & ltc_keys:
        a = entries[kid]["neutral"]
        b = ltc[kid]
        if a == b:
            match += 1
        else:
            mismatch.append((kid, a, b))
    print("exact match:", match, "/", len(ltf_keys & ltc_keys), "mismatch:", len(mismatch))
    for kid, a, b in mismatch[:12]:
        print("MISMATCH", kid)
        print("  ltf:", repr(a[:150]))
        print("  ltc:", repr(b[:150]))


if __name__ == "__main__":
    main()