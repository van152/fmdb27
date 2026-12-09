"""Decode observed FM24 binary-JSON values for static research, not game code.

Nibble-format cross-reference (independently validated on local payloads):
https://github.com/appleface2050/FM24-Engine-Research/blob/main/inspect_simatch.py
No unit/scaling or active-version selection is inferred by this decoder.
"""
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.stdout.reconfigure(encoding="utf-8")

class Decoder:
    def __init__(self, payload):
        self.payload = payload
        self.cursor = 0

    def read(self, count):
        stop = self.cursor + count
        if count < 0 or stop > len(self.payload):
            raise ValueError(f"read outside payload at {self.cursor:#x}")
        result = self.payload[self.cursor:stop]
        self.cursor = stop
        return result

    def value(self, depth=0):
        if depth > 100:
            raise ValueError("excessive nesting")
        location = self.cursor
        marker = self.read(1)[0]
        kind, inline = marker % 16, marker // 16
        if kind == 0:
            return None
        if kind == 2:
            return inline - 8 if inline else struct.unpack("<i", self.read(4))[0]
        if kind == 7:
            return float(inline-1) if inline else struct.unpack("<d", self.read(8))[0]
        if kind not in (8, 9, 10):
            raise ValueError(f"unsupported type {marker:#x} at {location:#x}")
        count = inline-1 if inline else struct.unpack("<I", self.read(4))[0]
        if count > 2000000:
            raise ValueError("excessive item count")
        if kind == 8:
            return self.read(count).decode("utf-8")
        if kind == 9:
            return [self.value(depth+1) for _ in range(count)]
        result = {}
        for _ in range(count):
            length = self.read(1)[0]
            name = self.read(length).decode("utf-8")
            if name in result:
                raise ValueError(f"duplicate object key {name!r}")
            result[name] = self.value(depth+1)
        return result

def decode(path):
    payload = path.read_bytes()
    decoder = Decoder(payload)
    result = decoder.value()
    if decoder.cursor != len(payload):
        raise ValueError(f"trailing {len(payload)-decoder.cursor} bytes")
    return result

if __name__ == "__main__":
    paths = []
    for folder in ("training", "configs", "simatch"):
        paths.extend((ROOT / "resources_modding" / folder).rglob("*.jsb"))
    index = []
    for path in paths:
        relative = path.relative_to(ROOT / "resources_modding")
        record = {"source": str(relative), "bytes": path.stat().st_size}
        try:
            value = decode(path)
            output = (ROOT / "reports/modding_decoded" / relative).with_suffix(".json")
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
            record.update(output=str(output.relative_to(ROOT)), fully_consumed=True,
                          top_type=type(value).__name__, top_count=len(value) if isinstance(value, (dict,list)) else None,
                          top_keys=list(value)[:12] if isinstance(value,dict) else None)
        except Exception as exc:
            record["error"] = str(exc)
        index.append(record)
    (ROOT / "reports/modding_jsb_decode_index.json").write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"attempted":len(index), "decoded":sum(x.get("fully_consumed",False) for x in index),
                      "errors":[x for x in index if "error"in x],
                      "training":[x for x in index if x["source"].startswith("training")],
                      "physics":[x for x in index if "physical_constraints"in x["source"]]}, ensure_ascii=False, indent=2))
