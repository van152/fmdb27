import sys, struct
sys.path.insert(0, r"<fm24-db>/scripts")
import fm24_config as cfg
cfg.ensure_vendor()
p = cfg.GAME_DIR / "data" / "game" / "hints.fmf"
data = p.read_bytes()
print("size", len(data))
print("head64", data[:64].hex())
print("ascii", data[:64])
# FMF_MAGIC?
from t112_fm24_reader import FMF_MAGIC, DAT_MAGIC
print("FMF_MAGIC", FMF_MAGIC)
i = data.find(FMF_MAGIC)
print("first FMF_MAGIC at", i)
if i >= 0:
    print("around", data[i:i+48].hex())
    toc = i + 9 + struct.unpack_from("<Q", data, i + 9)[0]
    base = i + 9 + struct.unpack_from("<Q", data, i + 17)[0]
    print("toc", toc, "base", base)
    print("toc bytes", data[toc:toc+40].hex())
