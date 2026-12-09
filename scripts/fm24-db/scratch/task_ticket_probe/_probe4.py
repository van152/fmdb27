import sys
sys.path.insert(0, r"<fm24-db>/scripts")
sys.path.insert(0, r"<fm24-db>/scratch/task_ticket_probe")
import fm24_config as cfg
cfg.ensure_vendor()
import zstandard as zstd
from fmf_extract import read_layout
ZSTD = bytes.fromhex("28b52ffd")
p = cfg.GAME_DIR / "data" / "game" / "properties.fmf"
data = p.read_bytes()
lay = read_layout(data)
for e in lay["entries"]:
    if "team properties" in e["path"]:
        off = lay["data_base"] + e["offset"]
        print("packed", e["packed_size"], "size", e["size"])
        z = data[off:off+32].find(ZSTD)
        pos = off + z
        end = off + e["packed_size"]
        d = zstd.ZstdDecompressor()
        total = b""
        nframes = 0
        while pos < end:
            if data[pos:pos+4] != ZSTD:
                print("non-zstd at", pos, data[pos:pos+8].hex()); break
            fr = d.decompressobj()
            chunk = fr.decompress(data[pos:end])
            total += chunk
            nframes += 1
            consumed = len(data[pos:end]) - len(fr.unused_data)
            print(f"  frame{nframes} chunk={len(chunk)} total={len(total)} consumed={consumed} eof={fr.eof}")
            if consumed <= 0: break
            pos += consumed
        print("TOTAL", len(total), "expected", e["size"], "frames", nframes)
        open(r"<fm24-db>/scratch/task_ticket_probe/extracted/team_properties.xml","wb").write(total)
