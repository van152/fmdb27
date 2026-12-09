"""T13 exploration: verify extracted example#2.ltf vs zip CRC, stream-scan LTF structure."""
import re
import sys
import zlib
import zipfile
from collections import Counter
from pathlib import Path

REPO = Path(r"<fm27game>")
ZIP = Path(r"<steam-lib>/steamapps/common/Football Manager 27\data\game_simulation\templates\user_folder\languages\example.zip")
LTF = REPO / "tracks/t13_ltf_ltc_engine/example_zip_extracted/example#2.ltf"

def main():
    z = zipfile.ZipFile(ZIP)
    info = z.getinfo("example#2.ltf")
    crc = 0
    n = 0
    with LTF.open("rb") as f:
        while chunk := f.read(1 << 20):
            crc = zlib.crc32(chunk, crc)
            n += len(chunk)
    print(f"ltf size={n} zip_size={info.file_size} crc_match={crc == info.CRC} ({crc:08x} vs {info.CRC:08x})")

    line_kinds = Counter()
    directives = Counter()
    str_counts = Counter()
    key_ids = []
    comments = 0
    no_comment = 0
    samples_multi = []
    cur_key = None
    cur_strs = 0
    weird = []
    key_re = re.compile(rb"^KEY-(\d+): ?(.*)$")
    str_re = re.compile(rb"^STR-(\d+): ?(.*)$")
    other_samples = Counter()
    max_str_idx = 0
    empty_str = 0
    nonempty_str = 0
    with LTF.open("rb") as f:
        first = True
        for raw in f:
            if first:
                raw = raw.lstrip(b"\xef\xbb\xbf")
                first = False
            line = raw.rstrip(b"\r\n")
            if not line:
                line_kinds["blank"] += 1
                if cur_key is not None:
                    str_counts[cur_strs] += 1
                    if cur_strs > 1 and len(samples_multi) < 5:
                        samples_multi.append(cur_key)
                    cur_key = None
                    cur_strs = 0
                continue
            m = key_re.match(line)
            if m:
                line_kinds["KEY"] += 1
                kid = int(m.group(1))
                key_ids.append(kid)
                cur_key = kid
                cur_strs = 0
                if b"[COMMENT " in m.group(2):
                    comments += 1
                else:
                    no_comment += 1
                continue
            m = str_re.match(line)
            if m:
                line_kinds["STR"] += 1
                idx = int(m.group(1))
                max_str_idx = max(max_str_idx, idx)
                cur_strs += 1
                if m.group(2):
                    nonempty_str += 1
                else:
                    empty_str += 1
                continue
            if line.startswith(b"#"):
                line_kinds["comment#"] += 1
                continue
            if b":" in line and len(line) < 80:
                tag = line.split(b":", 1)[0]
                directives[tag.decode("utf-8", "replace")] += 1
                line_kinds["directive"] += 1
                continue
            line_kinds["OTHER"] += 1
            if len(weird) < 10:
                weird.append(line[:120])
            other_samples[line[:40]] += 1
    if cur_key is not None:
        str_counts[cur_strs] += 1

    print("line_kinds:", dict(line_kinds))
    print("directives:", dict(directives))
    print("str_counts per key:", dict(str_counts))
    print("max STR index:", max_str_idx, "empty STR:", empty_str, "nonempty STR:", nonempty_str)
    print("keys:", len(key_ids), "min:", min(key_ids), "max:", max(key_ids),
          "sorted:", key_ids == sorted(key_ids), "unique:", len(set(key_ids)))
    print("with comment:", comments, "without:", no_comment)
    print("multi-STR samples:", samples_multi)
    print("weird lines:", weird)
    print("other sample heads:", other_samples.most_common(10))
    # id gaps
    gaps = Counter()
    prev = None
    for k in key_ids:
        if prev is not None:
            gaps[k - prev] += 1
        prev = k
    print("top id gaps:", gaps.most_common(10))

if __name__ == "__main__":
    main()