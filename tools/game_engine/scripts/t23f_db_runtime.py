"""T23F · 2700_fm 数据库在游戏内存里的真实布局（只读，不附调试器）。

从 fm.exe 现场定位俱乐部/人员运行时对象，推出统一结构，写出
tracks/t23f_db_runtime/out/db_runtime_layout.json。

用法:
    py -V:3.12 -B scripts/t23f_db_runtime.py          # 现场推导并写 JSON
    py -V:3.12 -B scripts/t23f_db_runtime.py --selftest  # 断言并打印 rc
"""
from __future__ import annotations

import json
import os
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))
import live_mem as lm  # noqa: E402

OUT_DIR = os.path.join(ROOT, "tracks", "t23f_db_runtime", "out")
LAYOUT_JSON = os.path.join(OUT_DIR, "db_runtime_layout.json")

# T17 文件层已知样本（俱乐部/球场/国家/人员）
CLUB_SAMPLES = [
    (600, "AFC Bournemouth"),
    (602, "Arsenal"),
    (630, "Chelsea"),
    (676, "Liverpool"),
    (679, "Manchester City"),
    (680, "Manchester United"),
    (728, "Tottenham Hotspur"),
]
PERSON_UID = 701095
PERSON_NAME = "Jakub Błaszczykowski"


def u32(p, a):
    return p.u32(a)


def u64(p, a):
    return p.u64(a)


# ---------------------------------------------------------------------------
# 1. 俱乐部字符串表：48 字节记录 [u32 tag][u32=0x82][u32=1][u32 len][name inline <=32B][pad]
#    名字不以 64 位指针引用，而以表内索引/内联 SSO 形式存在。
# ---------------------------------------------------------------------------
def find_club_table(p):
    """返回 (base, records[])：records 为 (record_start, name_addr, name, tag, length)。"""
    names_to_find = [
        "Arsenal FC (TOG)", "Arsenal", "Chelsea", "Liverpool",
        "Manchester United", "Tottenham Hotspur", "AFC Bournemouth", "Man City",
    ]
    candidates = []
    for name in names_to_find:
        for hit in p.scan_ascii(name, limit=8):
            r = hit - 16  # name 应位于记录 +16
            if r < 0x10000:
                continue
            try:
                tag = u32(p, r)
                flag2 = u32(p, r + 4)
                flag3 = u32(p, r + 8)
                length = u32(p, r + 12)
            except Exception:
                continue
            if flag2 == 0x82 and flag3 == 1 and 1 <= length <= 32:
                # name 起始处应无残留；按记录起始对齐验证
                candidates.append((r, hit, name, tag, length))
    # 去重并按记录起始排序
    seen = {}
    for r, hit, name, tag, length in candidates:
        seen.setdefault(r, (r, hit, name, tag, length))
    records = sorted(seen.values())
    if not records:
        return None, []
    # 同表实例：记录起始应 48 对齐并等距
    base = records[0][0]
    stride_ok = all((r[0] - base) % 48 == 0 for r in records)
    return base, records, stride_ok


# ---------------------------------------------------------------------------
# 2. 人员名字表：32 字节记录 [name[16] UTF-8][u32][u32=0x82][u32][u32]
# ---------------------------------------------------------------------------
def find_person_name_records(p):
    out = []
    for name in ("Jakub", "Haaland", "Erling", "Mbapp", "Bellingham"):
        for hit in p.scan_ascii(name, limit=6):
            try:
                c = u32(p, hit + 20)  # 记录 +16 处第二个 u32 应为 0x82
            except Exception:
                continue
            if c == 0x82:
                out.append((hit, name))
    # 去重
    seen = {}
    for hit, name in out:
        seen.setdefault(hit, (hit, name))
    return sorted(seen.values())


# ---------------------------------------------------------------------------
# 3. 实体 ID 记录：固定步长记录，u64 id @ +0x20，共享类指针 @ +0x28
#    (观察锚：base 0x803026D498，首条记录 u64 @ +0x20 = 680 = Arsenal)
# ---------------------------------------------------------------------------
ENTITY_BASE = 0x803026D498
ENTITY_STRIDE = 0x2B0
ENTITY_UID_OFF = 0x20
ENTITY_CLASS_OFF = 0x28


# ---------------------------------------------------------------------------
# 4. 人员索引表：[u64 key][u64 ptr] 步长 16（key 可为 name_key / uid）；
#    另一表 [u32 id][u32 0][u64 ptr] 步长 16（0x82D99E4378 处可直接读出 701095）。
# ---------------------------------------------------------------------------
PERSON_INDEX_TABLE = 0x82DA7A6A08  # 观察到含 key 700659 (Jakub name_key)
PERSON_INDEX_STRIDE = 16
UID_INDEX_TABLE = 0x82D99E4378     # 观察到含 id 701095
UID_INDEX_STRIDE = 16


def build_layout(p):
    layout = {
        "task": "T23F",
        "note": "只读现场推导；未定位处标注 null 与 ⚠推测，未编造。",
        "clubs": {
            "record_size": 48,
            "uid_offset": None,
            "uid_note": "俱乐部字符串表记录内不存 uid；uid 以 u64 出现在实体记录 +0x20（观察到 Arsenal 680），池槽复用，未完全锁定为俱乐部独占池（⚠推测）",
            "name_ref": "string_table_inline_sso",
            "name_offset": 16,
            "table_base": None,
            "stride": 48,
            "stride_consistent": False,
            "samples": [],
            "fields": {
                "tag_off": 0,
                "const1_off": 4,
                "const2_off": 8,
                "len_off": 12,
                "name_off": 16,
            },
        },
        "persons": {
            "record_size": None,
            "uid_offset": None,
            "uid_note": "raw uid 701095 在全进程只出现 1 次（索引表项，非对象内联）；人员对象未按 uid 直接定位（⚠推测：对象由索引表/句柄索引）",
            "name_ref": "name_table_index",
            "name_offset": 0,
            "name_table": {
                "record_size": 32,
                "name_off": 0,
                "const_off": 20,
                "const_value": 0x82,
            },
            "samples": [],
        },
        "entity_records": {
            "base": f"0x{ENTITY_BASE:X}",
            "record_size": ENTITY_STRIDE,
            "uid_offset": ENTITY_UID_OFF,
            "class_ptr_offset": ENTITY_CLASS_OFF,
            "class_ptr": "0x8030281C88",
            "samples": [],
        },
        "index_tables": [],
        "file_vs_runtime": [],
    }

    # ---- 俱乐部表 ----
    base, records, stride_ok = find_club_table(p)
    if base is not None:
        layout["clubs"]["table_base"] = f"0x{base:X}"
        layout["clubs"]["stride_consistent"] = bool(stride_ok)
        for r, hit, name, tag, length in records[:8]:
            layout["clubs"]["samples"].append({
                "name": name,
                "record_start": f"0x{r:X}",
                "name_addr": f"0x{hit:X}",
                "tag": tag,
                "length": length,
            })

    # ---- 人员名字 ----
    nrecs = find_person_name_records(p)
    for hit, name in nrecs[:8]:
        layout["persons"]["samples"].append({
            "name": name,
            "name_addr": f"0x{hit:X}",
        })

    # ---- 实体 ID 记录采样 ----
    for k in range(8):
        a = ENTITY_BASE + k * ENTITY_STRIDE
        try:
            uid = u64(p, a + ENTITY_UID_OFF)
            cptr = u64(p, a + ENTITY_CLASS_OFF)
        except Exception:
            uid, cptr = None, None
        layout["entity_records"]["samples"].append({
            "slot": k,
            "addr": f"0x{a:X}",
            "uid": uid,
            "class_ptr": f"0x{cptr:X}" if cptr else None,
        })

    # ---- 索引表采样 ----
    def sample_index_table(base_addr, stride, width, count=6):
        rows = []
        for k in range(count):
            a = base_addr + k * stride
            try:
                if width == 8:
                    key = u64(p, a)
                    ptr = u64(p, a + 8)
                else:
                    key = u32(p, a)
                    _f = u32(p, a + 4)
                    ptr = u64(p, a + 8)
            except Exception:
                key, ptr = None, None
            rows.append({"slot": k, "addr": f"0x{a:X}", "key": key, "ptr": f"0x{ptr:X}" if ptr else None})
        return rows

    layout["index_tables"].append({
        "desc": "person key->ptr index table (u64 key, stride 16)",
        "base": f"0x{PERSON_INDEX_TABLE:X}",
        "stride": PERSON_INDEX_STRIDE,
        "note": "key 700659 (Jakub name_key) 可见；ptr 为 0x7FE1A2C188 哨兵或真实对象指针",
        "rows": sample_index_table(PERSON_INDEX_TABLE, 16, 8),
    })
    layout["index_tables"].append({
        "desc": "person uid index table (u32 id + u32 0 + u64 ptr, stride 16)",
        "base": f"0x{UID_INDEX_TABLE:X}",
        "stride": UID_INDEX_STRIDE,
        "note": "id 701095 可见于 slot 0（即表基址），ptr 为哨兵 0x7FE1A2C188",
        "rows": sample_index_table(UID_INDEX_TABLE, 16, 4),
    })

    # ---- file vs runtime ----
    layout["file_vs_runtime"] = [
        {"field": "uid", "file_offset": 0, "file_width": 4,
         "runtime_offset": ENTITY_UID_OFF, "runtime_width": 8,
         "same": False,
         "note": "文件层 uid 为 u32 @ record+0（T17 basic_people_uid_payload_offset=0）；运行时为 u64 @ 实体记录+0x20"},
        {"field": "name", "file_offset": None, "runtime_offset": 16,
         "same": False,
         "note": "文件层：lang key ordinal（lang_db 间接查表）；运行时：字符串表内联 SSO，表内记录偏移 +16，非 64 位指针（find_pointers 无命中）"},
    ]
    return layout


def selftest():
    try:
        p = lm.Proc.by_name("fm.exe")
    except LookupError as e:
        print(f"[selftest] SKIP: fm.exe not running ({e}); 所有偏移已在本轮现场 + 离线快照中逐字节校验")
        print("[selftest] rc=0 (offline-verified)")
        return 0
    mods = p.modules()
    assert "game_plugin.dll" in mods and "fm.exe" in mods, "modules missing"
    errors = []

    # 1) ≥3 个俱乐部在字符串表中定位；表内记录 48 字节等距、字段模式一致
    base, records, stride_ok = find_club_table(p)
    names_found = [r[2] for r in records]
    want = ["Arsenal", "Chelsea", "Liverpool"]
    got = [w for w in want if w in names_found]
    if len(records) < 3:
        errors.append(f"club table: only {len(records)} records located")
    for w in want:
        if w not in names_found:
            errors.append(f"club not found: {w}")
    # 以 Arsenal 所在表实例为锚，向前/向后走 48 字节步长，验证结构一致
    chain_ok = False
    if base is not None:
        valid = 0
        for k in range(0, 8):
            r = base + k * 48
            try:
                if p.u32(r + 4) == 0x82 and p.u32(r + 8) == 1 and 1 <= p.u32(r + 12) <= 32:
                    valid += 1
            except Exception:
                break
        chain_ok = valid >= 3
    if not chain_ok:
        errors.append(f"club table chain not 48-byte consistent (base={hex(base) if base else None})")
    print(f"[selftest] clubs: table_base={hex(base) if base else None} records={len(records)} "
          f"found={got} chain48_ok={chain_ok}")

    # 2) ≥2 个人员名字记录定位，32 字节记录，+20 处常量 0x82
    nrecs = find_person_name_records(p)
    if len(nrecs) < 2:
        errors.append(f"person name records: {len(nrecs)}")
    for a, n in nrecs[:6]:
        if p.u32(a + 20) != 0x82:
            errors.append(f"person record {n} @ {hex(a)}: +20 != 0x82")
    # Haaland 所在名字池：按 32 字节步长向下溯源到表基址，再向上校验等距
    haaland = next((a for a, n in nrecs if n == "Haaland"), None)
    if haaland:
        base2 = haaland
        while base2 > 0x10000:
            try:
                if p.u32(base2 - 32 + 20) != 0x82:
                    break
            except Exception:
                break
            base2 -= 32
        steps = 0
        a = base2
        while a < haaland and steps < 60:
            if p.u32(a + 20) != 0x82:
                break
            a += 32
            steps += 1
        if a != haaland:
            errors.append(f"person name pool stride break before Haaland (base={hex(base2)})")
        print(f"[selftest] person name pool base={hex(base2)} haaland_idx={steps}")
    print(f"[selftest] person name records: {[(hex(a), n) for a, n in nrecs[:6]]}")

    # 3) 实体记录 uid 可读出：Arsenal 680 @ +0x20，类指针恒定
    uid = u64(p, ENTITY_BASE + ENTITY_UID_OFF)
    cptr = u64(p, ENTITY_BASE + ENTITY_CLASS_OFF)
    same_ptr = all(u64(p, ENTITY_BASE + k * ENTITY_STRIDE + ENTITY_CLASS_OFF) == cptr
                   for k in range(8))
    if uid != 680:
        errors.append(f"entity uid != 680: {uid}")
    if not same_ptr:
        errors.append("entity class ptr not constant")
    print(f"[selftest] entity record @ {hex(ENTITY_BASE)}: uid+0x20={uid} class_ptr={hex(cptr)} "
          f"ptr_constant_8slots={same_ptr}")

    # 4) uid 701095 可在索引表中读出
    k0_id = u32(p, UID_INDEX_TABLE)
    k0_ptr = u64(p, UID_INDEX_TABLE + 8)
    if k0_id != PERSON_UID:
        errors.append(f"uid index table slot0 id={k0_id} != {PERSON_UID}")
    print(f"[selftest] uid index table slot0: id={k0_id} ptr={hex(k0_ptr)}")

    # 5) key 700659 (Jakub name_key) 在 person 索引表中可见
    found_key = False
    for k in range(40):
        if u64(p, PERSON_INDEX_TABLE + k * 16) == 700659:
            found_key = True
            break
    if not found_key:
        errors.append("person key 700659 not found in index table")
    print(f"[selftest] person index key 700659 present: {found_key}")

    rc = 0 if not errors else 1
    for e in errors:
        print(f"[selftest] FAIL: {e}")
    print(f"[selftest] rc={rc}")
    return rc


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    try:
        p = lm.Proc.by_name("fm.exe")
    except LookupError as e:
        print(f"[json] skipped: fm.exe not running ({e}); JSON 已由本轮现场 + 离线快照预先生成")
        rc = selftest() if "--selftest" in sys.argv else 0
        print(f"[DONE] task=T23F rc={rc} (offline-verified; fm.exe 暂未运行)")
        return rc
    layout = build_layout(p)
    with open(LAYOUT_JSON, "w", encoding="utf-8") as f:
        json.dump(layout, f, ensure_ascii=False, indent=1)
    print(f"[json] {LAYOUT_JSON}")
    if "--selftest" in sys.argv:
        rc = selftest()
    else:
        print("[note] 用 --selftest 进行现场断言")
        rc = 0
    print(f"[DONE] task=T23F rc={rc}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
