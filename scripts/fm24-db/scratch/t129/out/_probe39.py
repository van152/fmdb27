import sys, struct
sys.path.insert(0, r"<work-root>/fm24/tools/python")
sys.path.insert(0, r"<work-root>/fm24/scripts")
import modding_read_dbdat as m
from pathlib import Path

data, lay = m._read_archive(Path(r"<work-root>/fm24/input/lang_db_2400.dat"))
base = lay["data_base"]
e = [x for x in lay["entries"] if x["path"] == "lang_db/1000002person_names.dat"][0]
raw = m._decompress_entry(data, base, e)
print("len", len(raw), "count", struct.unpack_from("<I", raw, 8)[0])
for off in range(0, 400, 16):
    chunk = raw[off:off+16]
    print(f"{off:04x}", chunk.hex(" "), "".join(chr(c) if 32<=c<127 else "." for c in chunk))
