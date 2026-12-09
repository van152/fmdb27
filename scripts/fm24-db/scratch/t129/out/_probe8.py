import sys, struct
sys.path.insert(0, r"<work-root>/fm24/tools/python")
sys.path.insert(0, r"<work-root>/fm24/scripts")
import modding_read_dbdat as m
from pathlib import Path

data, lay = m._read_archive(Path(r"<work-root>/fm24/input/lang_db_2400.dat"))
base = lay["data_base"]
ent = {e["path"].split("/")[1]: e for e in lay["entries"]}
raw = m._decompress_entry(data, base, ent["8_18.dat"])
print("len", len(raw), "count", struct.unpack_from("<I", raw, 8)[0])
print(raw[:8].hex(" "))
for off in range(0, 400, 16):
    print(f"{off:04x}", raw[off:off+16].hex(" "), "".join(chr(c) if 32<=c<127 else "." for c in raw[off:off+16]))
