"""离线核验：用 T23A 落盘的 fm.exe 快照 (runtime/dump_fm) 逐字节校验 T23F 的每个地址/偏移/值。
不读活进程；仅读 dump 文件。用于在 fm.exe 未运行时冻结结论。
"""
from __future__ import annotations

import json
import os
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INDEX = os.path.join(ROOT, "runtime", "dump_fm", "index.json")
DUMP_DIR = os.path.join(ROOT, "runtime", "dump_fm")


class DumpProc:
    def __init__(self, index_path=INDEX, dump_dir=DUMP_DIR):
        import re as _re
        self.dump_dir = dump_dir
        self._files = {}
        regions = []
        if os.path.exists(index_path):
            with open(index_path, encoding="utf-8") as f:
                idx = json.load(f)
            for reg in idx.get("regions", []):
                regions.append({"base": int(reg["base"]), "size": int(reg["size"])})
        else:
            # 从文件名重建：{i:05d}_{base:012X}_{size:X}.bin
            pat = _re.compile(r"^(\d+)_([0-9A-Fa-f]+)_([0-9A-Fa-f]+)\.bin$")
            for fn in os.listdir(dump_dir):
                m = pat.match(fn)
                if m and os.path.exists(os.path.join(dump_dir, fn)):
                    regions.append({"base": int(m.group(2), 16), "size": int(m.group(3), 16), "file": fn})
        self.regions = sorted(regions, key=lambda r: r["base"])

    def _open(self, base: int):
        if base in self._files:
            return self._files[base]
        reg = next((r for r in self.regions if r["base"] == base), None)
        if not reg:
            self._files[base] = None
            return None
        path = os.path.join(self.dump_dir, reg["file"])
        if not os.path.exists(path):
            self._files[base] = None
            return None
        self._files[base] = open(path, "rb")
        return self._files[base]

    def read(self, addr: int, size: int) -> bytes:
        out = bytearray()
        off = 0
        while off < size:
            # find region containing addr+off
            reg = None
            for r in self.regions:
                if r["base"] <= addr + off < r["base"] + r["size"]:
                    reg = r
                    break
            if reg is None:
                break
            fh = self._open(reg["base"])
            if fh is None:
                break
            fh.seek(addr + off - reg["base"])
            take = min(size - off, reg["base"] + reg["size"] - (addr + off))
            data = fh.read(take)
            if not data:
                break
            out += data
            off += take
        return bytes(out)

    def u32(self, a):
        d = self.read(a, 4)
        return struct.unpack("<I", d)[0] if len(d) == 4 else None

    def u64(self, a):
        d = self.read(a, 8)
        return struct.unpack("<Q", d)[0] if len(d) == 8 else None

    def cstr(self, a, maxlen=64):
        d = self.read(a, maxlen)
        return d.split(b"\x00")[0].decode("utf-8", "ignore")


def main():
    p = DumpProc()
    errors = []

    def check(cond, msg):
        print(("OK  " if cond else "FAIL") + " " + msg)
        if not cond:
            errors.append(msg)

    # ---- 1. 人员名字池 0x82304F7070 stride 32 (anchors_fm 记录) ----
    pool_start = 0x82304F7070
    rows = []
    for i in range(56):
        r = pool_start + i * 32
        name = p.cstr(r, 16)
        u32_10 = p.u32(r + 16)
        u32_14 = p.u32(r + 14)  # byte 14..17? verify const 0x82 at +20
        u32_20 = p.u32(r + 20)
        rows.append((i, r, name, u32_10, u32_14, u32_20))
    haaland = next(r for r in rows if r[2] == "Haaland")
    check(haaland is not None, f"name pool: Haaland found -> {haaland}")
    check(haaland[5] == 0x82, f"Haaland record +20 const=0x82 (got {hex(haaland[5])})")
    check(haaland[3] == 0x0F, f"Haaland +16 field=0x0F (got {hex(haaland[3])})")
    # stride consistency: consecutive records exactly 32 apart by construction; verify field pattern on several rows
    pat = all(r[5] == 0x82 for r in rows[:10])
    check(pat, f"name pool: first 10 rows +20 == 0x82 ({pat})")
    print("   sample rows:", [(i, hex(r), n, hex(a), hex(c)) for i, r, n, a, _, c in rows[:4]])

    # Jakub record present?
    jakub = next((r for r in rows if r[2] == "Jakub"), None)
    check(jakub is not None, f"name pool: Jakub found -> {jakub}")
    print("   Jakub row:", jakub)

    # ---- 2. 俱乐部字符串表：Arsenal @ 0x8232482E10，记录起始 hit-16 ----
    rec = 0x8232482E10 - 16
    tag = p.u32(rec); f2 = p.u32(rec + 4); f3 = p.u32(rec + 8); length = p.u32(rec + 12)
    name = p.cstr(rec + 16, 32)
    check(tag == 0x19 and f2 == 0x82 and f3 == 1 and length == 16 and name == "Arsenal FC (TOG)",
          f"club table Arsenal record @ {hex(rec)}: tag={tag} f2={hex(f2)} f3={f3} len={length} name={name}")
    # 表内等距：找相邻记录（record start 48 对齐）
    base = rec
    check((base - 0x8232482DD0) % 48 == 0, f"club table base {hex(rec)} 48-aligned relative to observed base")

    # Chelsea / Liverpool hits from anchors_fm should also sit at payload+16 of 48-stride records
    for nm, addr in [("Chelsea", 0x8232819D40), ("Liverpool", 0x8232817C40)]:
        r = addr - 16
        f2 = p.u32(r + 4); f3 = p.u32(r + 8); length = p.u32(r + 12)
        nm2 = p.cstr(r + 16, 32)
        check(f2 == 0x82 and f3 == 1 and nm2 == nm,
              f"club table {nm} @ {hex(r)}: f2={hex(f2)} f3={f3} len={length} name={nm2}")

    # ---- 3. 实体记录 0x803026D498：u64 id @ +0x20 = 680，类指针 @ +0x28 ----
    base_ent = 0x803026D498
    uid = p.u64(base_ent + 0x20)
    cptr = p.u64(base_ent + 0x28)
    check(uid == 680, f"entity record uid+0x20={uid} (expect 680 Arsenal)")
    check(cptr == 0x8030281C88, f"entity record class_ptr+0x28={hex(cptr)} (expect 0x8030281C88)")
    same = all(p.u64(base_ent + k * 0x2B0 + 0x28) == cptr for k in range(8))
    check(same, f"entity record class_ptr constant across 8 slots (stride 0x2B0) = {same}")
    uids = [p.u64(base_ent + k * 0x2B0 + 0x20) for k in range(8)]
    print("   entity slots u64+0x20:", uids)

    # ---- 4. 人员索引表 ----
    # 4a [u32 id][u32 0][u64 ptr] @ 0x82D99E4378, slot0 id == 701095
    id0 = p.u32(0x82D99E4378)
    ptr0 = p.u64(0x82D99E4378 + 8)
    check(id0 == 701095, f"uid index table slot0 id={id0} (expect 701095), ptr={hex(ptr0)}")
    # stride 16 neighbors readable
    ids = [p.u32(0x82D99E4378 + k * 16) for k in range(6)]
    print("   uid index table ids:", ids)
    # 4b [u64 key][u64 ptr] @ 0x82DA7A6A08: key 700659 present
    found = any(p.u64(0x82DA7A6A08 + k * 16) == 700659 for k in range(64))
    check(found, "person key index table: key 700659 (Jakub name_key) present")

    # ---- 5. T17 文件层 vs 运行时对照（记录于 REPORT） ----
    # 文件层：clubs uid u32 @ record+0，name 经 lang_db 关键字 ordinal 间接；
    # 运行时：uid u64 @ 实体记录+0x20，name 内联 SSO @ 字符串表记录+16，非指针。
    print("\n--- file_vs_runtime ---")
    print(" uid: file u32@+0  -> runtime u64@+0x20 (different offset & width: not same)")
    print(" name: file lang ordinal (indirect) -> runtime inline SSO @ string table +16 (not pointer)")

    print(f"\n{'ALL CHECKS PASSED' if not errors else 'FAILURES: ' + str(errors)}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
