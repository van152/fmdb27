import sys, json
sys.path.insert(0, r"<fm24-db>/scripts")
import fm24_config as cfg
cfg.ensure_vendor()
import t112_fm24_reader as reader
p = cfg.GAME_DIR / "data" / "game" / "hints.fmf"
data = p.read_bytes()
lay = reader.archive_layout(data)
print("data_base", lay["data_base"], "toc", lay["toc_offset"], "entries", len(lay["entries"]))
for e in lay["entries"][:5]:
    off = lay["data_base"] + e["offset"]
    print(e["path"], "off", off, "packed", e["packed_size"], "size", e["size"], "head", data[off:off+16].hex())
