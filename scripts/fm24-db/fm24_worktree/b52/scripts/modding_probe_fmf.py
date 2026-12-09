"""Inspect individual Zstandard frames, not an FMF directory-format implementation.

Read-only source access. Outputs live only under <workspace>/resources_probe.
Frame boundaries come from candidate magic bytes, then successful Zstd decoding.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools/python"))
sys.stdout.reconfigure(encoding="utf-8")
import zstandard as zstd

GAME = Path(r"<steam-lib>/steamapps/common/Football Manager 2024")
selected = [
    "data/game_simulation/training.fmf", "data/simatch.fmf",
    "data/simatchshared.fmf", "data/game/configs.fmf", "data/game/settings.fmf",
    "data/game/actions.fmf", "data/game/classes.fmf", "data/game/properties.fmf",
    "data/game/panels.fmf", "data/game/skins.fmf", "data/game_simulation/media.fmf",
    "data/database/resources.fmf", "data/comp editor.fmf",
]
all_results = []
for relative in selected:
    path = GAME / relative
    data = path.read_bytes()
    offsets = [m.start() for m in re.finditer(re.escape(b"\x28\xb5\x2f\xfd"), data)]
    folder = ROOT / "resources_probe" / path.stem
    folder.mkdir(parents=True, exist_ok=True)
    frames = []
    for i, offset in enumerate(offsets):
        end = offsets[i+1] if i+1 < len(offsets) else len(data)
        payload = data[offset:end]
        try:
            size = zstd.frame_content_size(payload)
            if size > 64 * 1024 * 1024:
                raise ValueError(f"frame content too large or unknown: {size}")
            obj = zstd.ZstdDecompressor().decompressobj()
            raw = obj.decompress(payload)
            if not obj.eof or len(raw) != size:
                raise ValueError("incomplete frame, size mismatch, or embedded magic candidate")
            consumed = len(payload) - len(obj.unused_data)
            extension = ".xml" if raw.lstrip().startswith((b"<", b"\xef\xbb\xbf<")) else ".bin"
            out = folder / f"frame_{i:04d}_{offset:08x}{extension}"
            out.write_bytes(raw)
            strings = [m.group().decode("ascii") for m in re.finditer(rb"[\x20-\x7e]{5,}", raw)]
            frames.append({"index": i, "offset": offset, "compressed_size": consumed,
                           "decoded_size": len(raw), "output": str(out.relative_to(ROOT)),
                           "sha256": hashlib.sha256(raw).hexdigest(),
                           "preview": strings[:8]})
        except Exception as exc:
            frames.append({"index": i, "offset": offset, "error": str(exc)})
    result = {"archive": relative, "size": len(data), "sha256": hashlib.sha256(data).hexdigest(),
              "header_hex": data[:30].hex(), "frames": frames}
    (folder / "frames.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    all_results.append(result)
    print(json.dumps({"archive": relative, "frames": len(frames),
                      "decoded_bytes": sum(f.get("decoded_size", 0) for f in frames),
                      "errors": [f for f in frames if "error" in f],
                      "first": frames[:2], "last": frames[-1:]}, ensure_ascii=False))
(ROOT / "reports/modding_fmf_frames.json").write_text(json.dumps(all_results, ensure_ascii=False, indent=2), encoding="utf-8")
