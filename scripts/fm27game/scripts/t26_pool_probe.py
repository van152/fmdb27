#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""只读探测对象池结构：KNOWLEDGE_ARRAY / SCOUTED_PERSON。"""
from __future__ import annotations
import json, struct, sys
from pathlib import Path
HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
from t25_live_broker import FileLock, connect_fm, LOCK_PATH, valid_ptr  # noqa: E402

POOLS = {"KNOWLEDGE_ARRAY": 0x586C200, "KNOWLEDGE": 0x586C258,
         "SCOUTED_PERSON": 0x5887D58, "SCOUTED_PERSON_TAG": 0x586FCE0}

def main():
    with FileLock(LOCK_PATH):
        pid, mod, prof, mem = connect_fm(2436)
        base = mod.base
        out = {}
        try:
            for name, rva in POOLS.items():
                raw = mem.read_bytes(base + rva, 0x60)
                d = {"rva": hex(rva), "hex": raw.hex(),
                     "qwords": [hex(struct.unpack_from("<Q", raw, o)[0]) for o in range(0,0x50,8)],
                     "dwords_38_48": [struct.unpack_from("<I", raw, o)[0] for o in range(0x38,0x4C,4)]}
                out[name] = d
            print(json.dumps(out, indent=2))
        finally:
            mem.close()
if __name__ == "__main__": main()
