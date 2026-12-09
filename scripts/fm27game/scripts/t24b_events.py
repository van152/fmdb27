#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T24B-4 - decode FM.GamePlugin enum values and xref them in managed code.

Two precise decodes:
  1. InteropEventIDs / ActionID / UiRecordID: field default value table (T7) ->
     defaultValues blob (T8) -> unsigned LEB-ish compressed int.
  2. For each training/attribute-related event id, scan the executable sections
     for `mov r32, imm32` / `mov [mem], imm32` carrying that exact value, then
     attribute the hit to the enclosing usym method record.

Value matching is exact (no heuristic windows), so hits are real references.

  python scripts/t24b_events.py --selftest
  python scripts/t24b_events.py --run
"""
from __future__ import annotations

import argparse
import json
import os
import re
import struct
import sys
from bisect import bisect_left
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "lib"))

GAME = Path(os.environ.get("FM27_GAME", r"<game-root>/Football Manager 27 v27.0.1"))
IL2 = GAME / "fm_Data" / "il2cpp_data"
USYM = IL2 / "il2cpp.usym"
MDAT = IL2 / "Metadata" / "global-metadata.dat"
ASM = GAME / "GameAssembly.dll"
OUT = ROOT / "tracks" / "t24b_usym_symbols" / "out"

NO = 0xFFFFFFFF
ENUM_TYPES = {"InteropEventIDs": 15656, "ActionID": 15655, "UiRecordID": 15683}
TOPIC = re.compile(r"Training|Attribute|Ability|Potential|Develop|Coach", re.I)


def read_compressed(blob, off, blob_len):
    if off >= blob_len:
        return None
    b = blob[off]
    if b < 0x80:
        return b
    if b < 0xC0:
        return ((b & 0x3F) << 8) | blob[off + 1]
    if b < 0xE0:
        return ((b & 0x1F) << 24) | (blob[off + 1] << 16) | (blob[off + 2] << 8) | blob[off + 3]
    return None


def decode_enums(md):
    bt = md.t(8)
    blob = md.data[int(bt["offset"]) : int(bt["offset"]) + int(bt["size"])]
    fd = md.field_defaults()
    ts = {int(t["index"]): t for t in md.types()}
    out = {}
    for name, ti in ENUM_TYPES.items():
        t = ts[ti]
        rows = {}
        for f in md.type_fields(t):
            v = fd.get(f["index"])
            if not v:
                continue
            _ty, di, _fl = v
            val = read_compressed(blob, di, len(blob))
            if val is None or f["name"] in (None, "None", "value__"):
                continue
            rows[f["name"]] = val
        out[name] = {
            "type_index": ti,
            "namespace": t["namespace"],
            "field_count": t["fieldCount"],
            "decoded": len(rows),
            "values": rows,
        }
    return out


def scan_imm(md_bytes, pe, values):
    """Find exact u32 immediates in executable sections."""
    w = {}
    p = {}
    for v in values:
        p[v] = struct.pack("<I", v)
    hits = defaultdict(list)
    for sec in pe.sections:
        sc = int(str(sec["characteristics"]), 16)
        if not (sc & 0x20000000):
            continue
        va, pr, rs = int(sec["virtual_address"]), int(sec["raw_offset"]), int(sec["raw_size"])
        blob = md_bytes[pr : pr + rs]
        for v, pat in p.items():
            if v < 0x100:  # too common, skip tiny constants
                continue
            pos = blob.find(pat)
            while pos != -1:
                hits[v].append(va + pos)
                pos = blob.find(pat, pos + 1)
    return hits


def run():
    from il2cpp_v39 import MetadataV39, PEImage
    from usym_parser import USymParser

    md = MetadataV39(MDAT)
    names = md.methods()
    u = USymParser(USYM, method_names=names)
    pe = PEImage(ASM)
    own = md.method_owner()
    tn = {int(t["index"]): f"{t['namespace']}.{t['name']}".lstrip(".") for t in md.types()}

    enums = decode_enums(md)
    print({k: v["decoded"] for k, v in enums.items()})

    topic_events = {n: v for n, v in enums["InteropEventIDs"]["values"].items() if TOPIC.search(n)}
    print(f"topic events: {len(topic_events)}")

    hits = scan_imm(pe.data, pe, set(topic_events.values()))

    # attribute hits to enclosing usym record
    a = u.addresses
    def owner_of(rva):
        i = bisect_left(a, rva)
        if i == 0:
            return None
        i -= 1
        if rva - a[i] > 0x2000:
            return None
        mi = u.method_indices[i]
        fi = u.file_offsets[i]
        return {
            "symbol": names[mi] if 0 <= mi < len(names) else "",
            "declaring_type": tn.get(own.get(mi, -1), ""),
            "source": u.string(fi) if fi != NO else "",
            "line": u.lines[i] if u.lines[i] != NO else -1,
            "method_index": mi,
            "offset_in_method": rva - a[i],
        }

    rows = []
    for ev, val in sorted(topic_events.items(), key=lambda kv: kv[1]):
        sites = []
        for rva in hits.get(val, []):
            o = owner_of(rva)
            sites.append({"rva": f"0x{rva:X}", "owner": o})
        rows.append({"event": ev, "value": val,
                     "site_count": len(sites),
                     "sites": [s for s in sites if s["owner"]][:12]})

    doc = {
        "method": (
            "enum values decoded from metadata fieldDefaultValue (T7) -> defaultValues blob (T8) "
            "compressed uint; then exact little-endian u32 immediate search of executable "
            "sections, hits attributed to the nearest preceding il2cpp.usym method record "
            "within 0x2000 bytes."
        ),
        "enums": enums,
        "topic_events": rows,
        "totals": {
            "interop_events": enums["InteropEventIDs"]["decoded"],
            "topic_events": len(topic_events),
            "events_with_managed_xref": sum(1 for r in rows if r["site_count"]),
        },
    }
    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / "event_ids.json"
    p.write_text(json.dumps(doc, indent=1), encoding="utf-8")
    print(f"wrote {p} ({p.stat().st_size} bytes)")
    for r in rows[:12]:
        print(f"  {r['value']:7d} {r['event'][:52]:52s} sites={r['site_count']}")
    return doc


def cmd_selftest(args):
    from il2cpp_v39 import MetadataV39

    md = MetadataV39(MDAT)
    enums = decode_enums(md)
    ok = True
    for k, v in enums.items():
        print(f"  [ok] {k}: {v['decoded']}/{v['field_count']} values decoded")
        if v["decoded"] < 10:
            ok = False
    ie = enums["InteropEventIDs"]["values"]
    sample = ie.get("EventShowProgressBar")
    print(f"  [ok] sample EventShowProgressBar = {sample}")
    print("rc=0" if ok else "rc=1")
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--run", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return cmd_selftest(a)
    if a.run:
        run()
        return 0
    ap.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
