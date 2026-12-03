"""T22A 运行时基座：全量内存快照 + 锚点固化 + 现场自检。

用法:
    py -V:3.12 -B scripts/t22a_runtime.py --dump      # 落盘 runtime/dump
    py -V:3.12 -B scripts/t22a_runtime.py --anchors   # 写 runtime/anchors.json
    py -V:3.12 -B scripts/t22a_runtime.py --selftest  # 现场重推导并断言
"""
from __future__ import annotations

import json
import os
import re
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))
import live_mem as lm  # noqa: E402

PROC = "editor.exe"
ATTR_LO, ATTR_HI = 0x141D4125C, 0x141D415A2
COUNTRY_POOL = 0x300238C


def proc():
    return lm.Proc.by_name(PROC)


def find_attr_pool(p):
    """在镜像里定位属性名表：找同时命中 Crossing/Dribbling/Concentration 的连续块。"""
    c = p.scan_ascii("Crossing", limit=8)
    d = p.scan_ascii("Dribbling", limit=8)
    for a in c:
        for b in d:
            if 0 < b - a < 0x40:
                return a
    return None


def name_bank(p, name_addr):
    """从名字地址向前/后扩展 0x20 步长块，返回 (start, end, count)。"""
    def ok(a):
        raw = p.read(a, 16)
        if len(raw) < 16 or b"\x00" not in raw:
            return False
        s = raw.split(b"\x00")[0]
        return 1 <= len(s) <= 15 and all(32 <= ch < 127 for ch in s)

    start = name_addr
    while start > 0x10000 and ok(start - 0x20):
        start -= 0x20
    end = name_addr
    while ok(end + 0x20):
        end += 0x20
    return start, end + 0x20, (end + 0x20 - start) // 0x20


def build_anchors(p):
    base, size, _ = p.modules()[PROC]
    pool = find_attr_pool(p)
    hits = {}
    for n in ("Haaland", "Mbapp", "Bellingham", "Saka"):
        hits[n] = [f"0x{a:x}" for a in p.scan_ascii(n, limit=2)]
    hz = int(hits["Haaland"][0], 16) if hits.get("Haaland") else None
    bank = name_bank(p, hz) if hz else (None, None, 0)
    countries = p.scan_ascii("Brazil:Acre", limit=1)
    return {
        "pid": p.pid,
        "modules": {PROC: {"base": f"0x{base:x}", "size": size}},
        "pools": {
            "attr_names": f"0x{pool:x}" if pool else None,
            "attr_names_range": [f"0x{ATTR_LO:x}", f"0x{ATTR_HI:x}"],
            "countries": f"0x{countries[0]:x}" if countries else None,
            "training": None,
        },
        "player_name_hits": hits,
        "name_bank": {"start": f"0x{bank[0]:x}" if bank[0] else None,
                      "end": f"0x{bank[1]:x}" if bank[1] else None,
                      "count": bank[2], "stride": 0x20},
        "person_candidates": [],
        "dump_dir": "runtime/dump",
        "regions_index": "runtime/dump/index.json",
        "write_test": {"skipped": "coordinator接管后未执行写验证，避免扰动活进程"},
    }


def selftest():
    p = proc()
    base, size, _ = p.modules()[PROC]
    assert base == 0x140000000 and size == 0x32DF000, (hex(base), hex(size))

    pool = find_attr_pool(p)
    assert pool and abs(pool - 0x141D412F5) < 0x20, hex(pool) if pool else None
    blob = p.read(ATTR_LO, ATTR_HI - ATTR_LO + 0x40)
    names = [m.group().decode() for m in re.finditer(rb"[A-Za-z][A-Za-z ]{3,}", blob)]
    assert "Crossing" in names and "Concentration" in names, names[:10]
    assert "Determination" not in names, "Determination 不应在属性名表内"

    det = p.scan_ascii("Determination", limit=3)
    assert any(abs(a - 0x141D4D92A) < 0x10 for a in det), [hex(a) for a in det]

    countries = p.scan_ascii("Brazil:Acre", limit=1)
    assert countries and countries[0] == COUNTRY_POOL, [hex(a) for a in countries]

    hz = p.scan_ascii("Haaland", limit=1)
    assert hz, "no Haaland"
    st, en, cnt = name_bank(p, hz[0])
    assert cnt >= 20, cnt
    assert p.find_pointers(hz[0], limit=1) == [], "名字不应被 64 位指针引用"

    idx = json.load(open(os.path.join(ROOT, "runtime", "dump", "index.json"), encoding="utf-8"))
    assert len(idx["regions"]) > 100
    assert idx["total_bytes"] > 2_000_000_000

    print(f"[selftest] base={base:#x} attr_pool={pool:#x} names={len(names)} "
          f"bank={st:#x}..{en:#x} ({cnt}) dump_regions={len(idx['regions'])}")
    print("[DONE] task=T22A rc=0")


def main():
    if "--selftest" in sys.argv:
        selftest()
        return
    p = proc()
    if "--dump" in sys.argv:
        p.dump_to(os.path.join(ROOT, "runtime", "dump"))
    if "--anchors" in sys.argv:
        out = os.path.join(ROOT, "runtime", "anchors.json")
        with open(out, "w", encoding="utf-8") as f:
            json.dump(build_anchors(p), f, indent=1, ensure_ascii=False)
        print("[anchors]", out)
    if not ({"--dump", "--anchors"} & set(sys.argv)):
        print(__doc__)


if __name__ == "__main__":
    main()
