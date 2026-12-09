#!/usr/bin/env python3
"""b37: replay-risk probe for the ``.cmt`` save members (person_db_changes and friends).

Decodes every ``.cmt`` member of a workspace save sample, censuses the change records
(``dtty``/``duni``/``prty``/``nwvl``) of the v3569 change-list members, and checks
whether the changed entities appear in the same save's ``game_db.dat``. The output is
the evidence behind the "does loading replay the cmt over game_db fields?" risk matrix
in ``reports/SAVE_WRITE_PROTO.md``.

Boundaries: static analysis only. The store/file is read from
``reports/save_decode/samples/``; nothing outside the workspace is written. Whether the
game *applies* these records is L4 evidence that does not exist in this workspace.

Usage:
    python -I scripts/cmt_replay_probe.py
    python -I scripts/cmt_replay_probe.py --save "reports/save_decode/samples/1 1-大连人.fm"

Exit codes: 0 = completed, 1 = a member failed to decode, 2 = usage / fatal error.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "reports" / "save_decode" / "samples"
DEFAULT_SAVE = SAMPLES / "1 1-大连人.fm"
OUT_JSON = ROOT / "reports" / "save_decode" / "cmt_replay_matrix.json"
CHANGE_LIST_VERSION = 3569  # same TAD/DBC version family as game_db.dat in the samples

if str(ROOT / "tools" / "python") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools" / "python"))
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.dont_write_bytecode = True

import modding_read_save as save_reader  # read-only reuse
import modding_decode_dbc as dbc  # read-only reuse: typed value/record decoder


def four_cc(value: int) -> str:
    raw = value.to_bytes(4, "little")
    if all(32 <= byte <= 126 for byte in raw):
        return raw[::-1].decode("ascii")
    return f"0x{value:08x}"


def collect_members(save: Path) -> tuple[dict[str, bytes], dict]:
    info = save_reader.parse_save(save)
    data = save.read_bytes()
    members: dict[str, bytes] = {}
    meta: dict[str, dict] = {}
    for entry in info["entries"]:
        if entry["extension"] != ".cmt":
            continue
        frame = data[entry["absolute_offset"]:
                     entry["absolute_offset"] + int(entry["packed_size"])]
        raw = save_reader.decompress_frame(frame, int(entry["size"]))
        name = entry["name"] + entry["extension"]
        members[name] = raw
        meta[name] = {"size": len(raw), "packed_size": int(entry["packed_size"]),
                      "magic": raw[:6].decode("latin1"),
                      "version": struct.unpack_from("<H", raw, 6)[0],
                      "u32_at_8": struct.unpack_from("<I", raw, 8)[0] if len(raw) >= 12 else None}
    return members, meta


def decode_change_list(raw: bytes, count: int) -> dict:
    reader = dbc.PayloadReader(raw)
    reader.pos = 12
    records = []
    error = None
    try:
        for _ in range(count):
            records.append(reader.value())
    except (ValueError, KeyError) as exc:
        error = f"{type(exc).__name__}: {exc}"
    shapes = collections.Counter()
    codes = collections.Counter()
    wire_types: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    duni_values = collections.Counter()
    dtty = collections.Counter()
    prty_values = collections.Counter()
    prty_wire: dict[str, str] = {}
    pairs = collections.Counter()
    for record in records:
        shape = []
        values: dict[str, object] = {}
        for field in record.get("fields", []):
            code = field["field_code_reversed_candidate"]
            shape.append(code)
            codes[code] += 1
            wire_types[code][field["value"]["wire_type"]] += 1
            value = field["value"].get("value")
            values[code] = value
            if code == "duni" and isinstance(value, int):
                duni_values[value] += 1
            if code == "dtty" and isinstance(value, int):
                dtty[value] += 1
            if code == "prty" and isinstance(value, int):
                prty_values[value] += 1
                prty_wire.setdefault(four_cc(value),
                                     field["value"]["wire_type"])
        if isinstance(values.get("duni"), int) and isinstance(values.get("prty"), int):
            pairs[(int(values["duni"]), int(values["prty"]))] += 1
        shapes[tuple(shape)] += 1
    repeated_halves = sum(1 for value in duni_values
                          if (value >> 32) == (value & 0xFFFFFFFF))
    return {
        "records_decoded": len(records),
        "records_requested": count,
        "bytes_consumed": reader.pos,
        "member_size": len(raw),
        "consumed_to_eof": reader.pos == len(raw),
        "error": error,
        "record_shapes": {"|".join(k): v for k, v in shapes.most_common(8)},
        "raw_field_code_counts": dict(codes.most_common()),
        "field_wire_types": {code: dict(counter.most_common())
                             for code, counter in sorted(wire_types.items())},
        "dtty_counts": dict(dtty.most_common()),
        "prty_property_counts": {four_cc(code): count
                                 for code, count in prty_values.most_common()},
        "prty_wire_types": prty_wire,
        "distinct_prty_codes": len(prty_values),
        "duplicate_duni_prty_pairs": sum(1 for count in pairs.values() if count > 1),
        "max_records_per_duni_prty": max(pairs.values()) if pairs else 0,
        "distinct_duni": len(duni_values),
        "duni_repeated_halves": repeated_halves,
        "top_duni": [{"duni": value, "records": n}
                     for value, n in duni_values.most_common(10)],
        "duni_values_sha256": hashlib.sha256(
            b"".join(struct.pack("<Q", value) for value in sorted(duni_values))).hexdigest(),
        "duni_min": min(duni_values) if duni_values else None,
        "duni_max": max(duni_values) if duni_values else None,
        "duni_values_list": sorted(duni_values),
    }


def collision_probe(duni_values: list[int], game_db: bytes, max_offsets: int = 6) -> dict:
    """Do the changed entities appear in game_db.dat, and where?

    Two levels of evidence, both searched at **every** byte alignment (the record
    stream has no guaranteed 8-byte alignment):

    * ``u64_exact`` - the full 8-byte duni value occurs in game_db.
    * ``u32_half`` - only the low 32-bit half occurs (weaker; can be coincidental).
    """
    try:
        import numpy as np
    except ImportError:  # pragma: no cover - numpy is present in this workspace
        return {"error": "numpy unavailable"}
    u64_values = np.array(sorted(set(duni_values)), dtype=np.uint64)
    u32_values = np.array(sorted({v & 0xFFFFFFFF for v in duni_values}), dtype=np.uint64)

    def scan(width: int, values, needle_to_units):
        found: dict[int, list[int]] = {}
        for phase in range(width):
            count = (len(game_db) - phase) // width
            if count <= 0:
                continue
            dtype = "<u8" if width == 8 else "<u4"
            words = np.frombuffer(game_db[phase : phase + count * width], dtype=dtype)
            mask = np.isin(words, values)
            for index in np.nonzero(mask)[0]:
                value = int(words[index])
                found.setdefault(value, []).append(phase + int(index) * width)
                if len(found[value]) >= max_offsets:
                    continue
        return found

    exact = scan(8, u64_values, None)
    half = scan(4, u32_values, None)
    hits = []
    for value in sorted(set(duni_values)):
        if value in exact:
            hits.append({"duni": value, "match": "u64_exact", "offsets": exact[value]})
        elif (value & 0xFFFFFFFF) in half:
            hits.append({"duni": value, "match": "u32_half_only",
                         "offsets": half[value & 0xFFFFFFFF]})
    exact_hits = sum(1 for hit in hits if hit["match"] == "u64_exact")
    return {
        "duni_probed": len(set(duni_values)),
        "duni_found_in_game_db": len(hits),
        "duni_found_exact_u64": exact_hits,
        "coverage": (len(hits) / len(set(duni_values))) if duni_values else None,
        "alignment_note": ("searched at every byte phase; a u32_half_only hit is weaker "
                           "evidence than an exact 8-byte hit"),
        "samples": hits[:20],
    }


def installation_db_probe(duni_values: list[int], path: Path) -> dict:
    """Are the changed person DUNIs rows of the *installation* people_db.dat?

    The changed ids are matched as exact 8-byte patterns at every byte phase of the
    previously decompressed stream (see reports/dbdat_decode/PEOPLE_DB.md).
    """
    try:
        import numpy as np
    except ImportError:  # pragma: no cover
        return {"error": "numpy unavailable"}
    if not path.is_file():
        return {"path": str(path), "error": "streamed people_db not on disk"}
    data = path.read_bytes()
    values = np.array(sorted(set(duni_values)), dtype=np.uint64)
    found: set[int] = set()
    for phase in range(8):
        count = (len(data) - phase) // 8
        if count <= 0:
            continue
        words = np.frombuffer(data[phase : phase + count * 8], dtype="<u8")
        for value in np.unique(words[np.isin(words, values)]):
            found.add(int(value))
    return {
        "path": str(path),
        "stream_bytes": len(data),
        "duni_probed": len(set(duni_values)),
        "duni_found": len(found),
        "coverage": len(found) / len(set(duni_values)) if duni_values else None,
        "note": ("exact 8-byte match at every byte phase; the stream itself is the workspace "
                 "decompression of the game's people_db.dat"),
    }


def risk_matrix(change: dict, collisions: dict) -> list[dict]:
    codes = change["prty_property_counts"]
    return [
        {
            "case": "duni_hit_and_prty_hit",
            "condition": ("game_db 里被编辑的记录与 cmt 某条记录的 duni 相同，且被编辑字段的 4CC "
                          "出现在该 cmt 成员的 prty 集合里"),
            "level": "HIGH",
            "basis": ("加载期 .cmt 成员会被打开、其条目逐条走 vtable 方法（L3，"
                      "reports/save_decode/IDA_LOAD_CHAIN.md §3）；若该条目被重放，"
                      "同字段的 game_db 值会被覆盖"),
            "strategy": ("①首轮不要编辑这些字段；②必须编辑时，同一 (duni, prty) 的 cmt 记录要么"
                         "一并改写（需要 .cmt 写支持，本轮未做）、要么在实测中确认重放不是覆盖式；"
                         "③保留原始 cmt 作为回滚点"),
        },
        {
            "case": "duni_hit_prty_miss",
            "condition": "duni 命中但被编辑字段的 4CC 不在 cmt 的 prty 集合中",
            "level": "MEDIUM",
            "basis": "字段不同，但同一实体的 cmt 记录仍会在加载期被处理；无法排除『重建该实体』类实现",
            "strategy": "小批量试写 + 用户 L4 实测（按 SAVE_WRITE_PROTO §4 采集）后再放开",
        },
        {
            "case": "duni_miss",
            "condition": "被编辑实体的 duni 不在该存档 .cmt 的任何记录中",
            "level": "LOW",
            "basis": "该存档的 cmt 只覆盖 %d 个 duni（本轮统计）" % change["distinct_duni"],
            "strategy": "仍按『只改既有记录等长字段、不增删记录』的既有约束执行",
        },
        {
            "case": "field_absent_from_cmt_codes",
            "condition": ("4CC 完全不在 cmt 的 %d 个 prty 码里（本轮只出现：%s）"
                          % (len(codes), ", ".join(f"{k}×{v}" for k, v in codes.items()))),
            "level": "LOW",
            "basis": ("该 cmt 只记录姓名字段（Pfna/Psna/Pcna/Pfln）与 4 条 DELE 及 3 条杂项；"
                      "CA/PA/身高/体重/合同类字段未出现在 prty 集合中"),
            "strategy": "按 game_db 单点写回流程执行；仍不得改变记录数量/长度",
        },
        {
            "case": "game_db_entity_not_in_collision_probe",
            "condition": "被编辑字段位于 game_db 中 cmt 覆盖不到的记录族",
            "level": "UNKNOWN",
            "basis": ("cmt 是 person 变更表；非 person 表（如俱樂部/球场）没有对应的 cmt 成员，"
                      "但 memory_pools/game_info 的联动仍未解（L1 阴性证据）"),
            "strategy": "按 SAVE_WRITE_PROTO 的残余风险清单处理，先做容器层回环验证",
        },
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description=".cmt replay-risk probe")
    parser.add_argument("--save", type=Path, default=DEFAULT_SAVE)
    parser.add_argument("--out", type=Path, default=OUT_JSON)
    parser.add_argument("--people-db", type=Path,
                        default=ROOT / "archive" / "people_bins" / "people_db_streamed_b22.bin",
                        help="decompressed installation people_db.dat (optional cross-check)")
    args = parser.parse_args()
    save = args.save
    if not save.is_absolute():
        save = ROOT / save
    if not save.is_file():
        print(f"error: save not found: {save}", file=sys.stderr)
        return 2
    try:
        sample = save_reader.ensure_save_copy(save)
        members, meta = collect_members(sample)
        if not members:
            print("error: no .cmt member found", file=sys.stderr)
            return 1
        info = save_reader.parse_save(sample)
        db_entry = next((e for e in info["entries"] if e["name"] == "game_db"), None)
        game_db = b""
        if db_entry is not None:
            data = sample.read_bytes()
            frame = data[db_entry["absolute_offset"]:
                         db_entry["absolute_offset"] + int(db_entry["packed_size"])]
            game_db = save_reader.decompress_frame(frame, int(db_entry["size"]))

        report: dict = {
            "source_sample": str(sample),
            "evidence_level": "L1 byte facts + L3 static code (see IDA_LOAD_CHAIN.md)",
            "members": {},
            "change_lists": {},
        }
        failed = 0
        for name, raw in sorted(members.items()):
            entry = dict(meta[name])
            entry["role"] = ("change list (version matches the game_db/DBC family)"
                             if entry["version"] == CHANGE_LIST_VERSION else
                             "history/auxiliary table (different serializer version)")
            report["members"][name] = entry
            if entry["version"] == CHANGE_LIST_VERSION:
                change = decode_change_list(raw, entry["u32_at_8"])
                if change["error"] or not change["consumed_to_eof"]:
                    failed += 1
                report["change_lists"][name] = change
                print(f"{name}: {change['records_decoded']}/{change['records_requested']} "
                      f"records, EOF={change['consumed_to_eof']}, "
                      f"{change['distinct_duni']} distinct duni, "
                      f"prty_codes={change['distinct_prty_codes']}")
            else:
                print(f"{name}: {entry['role']} (v{entry['version']}, "
                      f"{entry['size']} bytes) - no change-list decode attempted")

        primary = report["change_lists"].get("person_db_changes.cmt")
        if primary and game_db:
            collisions = collision_probe(primary["duni_values_list"], game_db)
            report["collision_probe"] = collisions
            print(f"collision probe: {collisions['duni_found_in_game_db']}/"
                  f"{collisions['duni_probed']} cmt duni found in game_db.dat "
                  f"(coverage {collisions['coverage']:.1%})")
            report["risk_matrix"] = risk_matrix(primary, collisions)
            people = args.people_db
            if people and not people.is_absolute():
                people = ROOT / people
            report["installation_people_db_probe"] = installation_db_probe(
                primary["duni_values_list"], people)
            probe = report["installation_people_db_probe"]
            print(f"installation people_db probe: {probe.get('duni_found')}/"
                  f"{probe.get('duni_probed')} cmt duni found "
                  f"({(probe.get('coverage') or 0):.1%})")
            print("prty 4CC census:",
                  ", ".join(f"{code}x{count}" for code, count
                            in primary["prty_property_counts"].items()))
            print(f"duplicate (duni, prty) pairs: {primary['duplicate_duni_prty_pairs']}")

        args.out.parent.mkdir(parents=True, exist_ok=True)
        # The full duni list (about 100 KB of JSON) is dropped from the on-disk report: it is
        # fully reproducible from this script and its sorted SHA-256 is kept for verification.
        for change in report["change_lists"].values():
            change.pop("duni_values_list", None)
        args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                            encoding="utf-8")
        print("report:", args.out)
        return 1 if failed else 0
    except (OSError, ValueError, KeyError, IndexError) as exc:
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
