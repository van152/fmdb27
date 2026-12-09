import sys, struct
sys.path.insert(0, r"<fm24-db>/scripts")
import fm24_config as cfg
cfg.ensure_vendor()
import zstandard as zstd
ZSTD = bytes.fromhex("28b52ffd")
p = cfg.GAME_DIR / "data" / "game" / "properties.fmf"
data = p.read_bytes()
sys.path.insert(0, r"<fm24-db>/scratch/task_ticket_probe")
from fmf_extract import read_layout
lay = read_layout(data)
for e in lay["entries"][:6]:
    off = lay["data_base"] + e["offset"]
    print(e["path"], "off", off, "packed", e["packed_size"], "size", e["size"])
    print("  bytes:", data[off:off+24].hex())
    z = data[off:off+32].find(ZSTD)
    print("  zstd at +", z)
    if z >= 0:
        d = zstd.ZstdDecompressor(); fr = d.decompressobj()
        try:
            raw = fr.decompress(data[off+z:off+e["packed_size"]])
            print("  decompressed", len(raw), "eof", fr.eof, "unused", len(fr.unused_data))
        except Exception as ex:
            print("  ERR", ex)
