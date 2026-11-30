"""Evidence-led, read-only structural reader for the FM27 2700 database."""
from __future__ import annotations

import argparse
import bisect
import json
import os
from pathlib import Path
import struct
import sys
import tempfile
from typing import Any

import zstandard

import fm27_config as cfg
import w2_02_containers as w2
import w6_01_db_evolution as evo

DAT_MAGIC = evo.DAT_MAGIC
TADC_MAGIC = evo.TADC_MAGIC
FMF_MAGIC = evo.FMF_MAGIC
ZSTD_MAGIC = w2.ZSTD_MAGIC
SUMMARY_SEP = w2.SUMMARY_SEP
THIRTEEN_DAT = cfg.THIRTEEN_DAT
VERIFIED_ORDINAL_TABLES = {
    "server_db.dat": (21, 181, 170),
    "client_db.dat": (21, 38, 27),
}
VERIFIED_CLIENT_COMPETITION_TABLE = (25, 127, 116)
VERIFIED_LANGUAGE_TABLES = (3, 9, 21, 25)
VERIFIED_HISTORY_GRIDS = {
    "pl_hist_id.dat": 44,
    "non_pl_hist_id.dat": 24,
}
VERIFIED_HISTORY_INDEXES = ("pl_hist_index.dat", "non_pl_hist_index.dat")


class DB2700Error(ValueError):
    """A structural invariant was not backed by the inspected bytes."""


def _u16(data: bytes, offset: int) -> int:
    if offset + 2 > len(data):
        raise DB2700Error("u16 header is truncated")
    return struct.unpack_from("<H", data, offset)[0]


def _u32(data: bytes, offset: int) -> int:
    if offset + 4 > len(data):
        raise DB2700Error("u32 header is truncated")
    return struct.unpack_from("<I", data, offset)[0]


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise DB2700Error(message)


def candidate_strings(data: bytes) -> list[tuple[int, int, str]]:
    """Find ``(offset, key, text)`` candidates shaped as key + length + UTF-8."""
    out: list[tuple[int, int, str]] = []
    for pos in range(12, len(data) - 8):
        key, size = struct.unpack_from("<II", data, pos)
        if not 0 < key < 0x80000000 or not 2 <= size <= 512 or pos + 8 + size > len(data):
            continue
        raw = data[pos + 8:pos + 8 + size]
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            continue
        if text.isprintable() and not any(ord(char) < 32 for char in text):
            out.append((pos, key, text))
    return out


def _strictly_increasing_rows(rows: list[tuple[int, int, str]]) -> list[tuple[int, int, str]]:
    tails: list[int] = []
    tail_indices: list[int] = []
    previous = [-1] * len(rows)
    for idx, (_offset, key, _text) in enumerate(rows):
        slot = bisect.bisect_left(tails, key)
        if slot == len(tails):
            tails.append(key)
            tail_indices.append(idx)
        else:
            tails[slot] = key
            tail_indices[slot] = idx
        if slot:
            previous[idx] = tail_indices[slot - 1]
    if not tail_indices:
        return []
    idx = tail_indices[-1]
    selected = []
    while idx >= 0:
        selected.append(rows[idx])
        idx = previous[idx]
    selected.reverse()
    return selected


def _strings_in_range(data: bytes, start: int, end: int) -> list[str]:
    values: list[str] = []
    seen: set[str] = set()
    for pos in range(start + 4, max(start + 4, end - 4)):
        size = _u32(data, pos)
        if not 1 <= size <= 512 or pos + 4 + size > end:
            continue
        try:
            text = data[pos + 4:pos + 4 + size].decode("utf-8")
        except UnicodeDecodeError:
            continue
        if text.isprintable() and not any(ord(char) < 32 for char in text) and text not in seen:
            seen.add(text)
            values.append(text)
    return values


def _histogram(values: list[int]) -> dict[str, int]:
    counts: dict[int, int] = {}
    for value in values:
        counts[value] = counts.get(value, 0) + 1
    return {str(key): counts[key] for key in sorted(counts)}


def inner_table_header(payload: bytes, label: str) -> dict[str, Any]:
    _require(len(payload) >= 12 and payload[:6] == DAT_MAGIC, f"{label}: bad inner tad. header")
    return {
        "inner_magic": payload[:6].hex(),
        "inner_word_u16_at_6": _u16(payload, 6),
        "declared_rows_u32_at_8": _u32(payload, 8),
        "record_data_relative_offset": 12,
        "payload_bytes": len(payload),
    }


def inspect_ordinal_table(payload: bytes, label: str, width: int,
                          ordinal_offset: int) -> dict[str, Any]:
    """Validate an exact fixed-stride region whose u32 equals the row ordinal."""
    header = inner_table_header(payload, label)
    count = header["declared_rows_u32_at_8"]
    data_bytes = len(payload) - 12
    _require(width > 0 and data_bytes >= count * width,
             f"{label}: stride {width} exceeds declared row count")
    _require(ordinal_offset + 4 <= width, f"{label}: ordinal offset is outside one row")
    matches = sum(
        _u32(payload, 12 + ordinal * width + ordinal_offset) == ordinal
        for ordinal in range(count)
    )
    tail = data_bytes - count * width
    _require(matches == count,
             f"{label}: only {matches}/{count} ordinal fields match their row index")
    return {
        **header,
        "record_stride_bytes": width,
        "ordinal_field_relative_offset": ordinal_offset,
        "ordinal_field_observation": "opaque u32; every observed value equals its zero-based row ordinal",
        "ordinal_matches": matches,
        "trailing_bytes_after_stride_records": tail,
        "field_semantics": "only the ordinal invariant is established; all other bytes remain opaque",
    }


def find_uid_pair(payload: bytes, uid: int) -> list[int]:
    pair = struct.pack("<II", uid, uid)
    offsets = []
    pos = 0
    while True:
        pos = payload.find(pair, pos)
        if pos < 0:
            return offsets
        offsets.append(pos)
        pos += 1


def find_name_uid_pair(payload: bytes, uid: int, name: str,
                       window: int = 160) -> dict[str, Any]:
    name_bytes = name.encode("utf-8")
    key = struct.pack("<I", uid)
    matches = []
    pos = 0
    while True:
        name_pos = payload.find(name_bytes, pos)
        if name_pos < 0:
            break
        begin = name_pos + len(name_bytes)
        stop = min(len(payload) - 8, begin + window)
        for pair_pos in range(begin, stop + 1):
            if payload[pair_pos:pair_pos + 4] == key and payload[pair_pos + 4:pair_pos + 8] == key:
                matches.append({
                    "name_payload_offset": name_pos,
                    "uid_pair_payload_offset": pair_pos,
                    "distance_after_name": pair_pos - begin,
                })
        pos = name_pos + 1
    return {"matches": matches, "match_count": len(matches)}


def inspect_history_offsets(values: list[int], grid: int) -> dict[str, Any]:
    _require(grid > 0, "history grid must be positive")
    _require(len(values) % 2 == 0, "history offsets are not u32 pairs")
    _require(all(first <= second for first, second in zip(values, values[1:])),
             "history offsets are not nondecreasing")
    _require(all(value % grid == 0 for value in values),
             f"history offsets violate the observed {grid}-byte grid")
    return {
        "u32_offset_count": len(values),
        "u32_pairs": len(values) // 2,
        "record_grid_bytes": grid,
        "all_offsets_divisible_by_grid": True,
        "field_semantics": "offset grid is structural; history record fields remain opaque",
    }


def inspect_history_index(prefix: bytes, label: str) -> dict[str, Any]:
    _require(len(prefix) >= 12, f"{label}: short index prefix")
    count, word = struct.unpack_from("<II", prefix, 0)
    expected_bytes = 8 + max(0, count - 1) * 8 + 4
    _require(len(prefix) == expected_bytes,
             f"{label}: expected {expected_bytes} decompressed bytes, got {len(prefix)}")
    pairs = [struct.unpack_from("<II", prefix, 8 + i * 8) for i in range(max(0, count - 1))]
    keys = [key for key, _ in pairs]
    return {
        "declared_count_u32_at_0": count,
        "opaque_word_u32_at_4": word,
        "decoded_pair_count": len(pairs),
        "keys_nondecreasing": all(first <= second for first, second in zip(keys, keys[1:])),
        "key_min": min(keys) if keys else None,
        "key_max": max(keys) if keys else None,
        "distinct_key_count": len(set(keys)),
        "field_semantics": "key ordering is structural; index entries are not assigned meanings",
    }


class DB2700Reader:
    def __init__(self, db_dir: Path | None = None):
        if db_dir is None:
            db_dir = Path(cfg.DB_DIR)
        self.db_dir = Path(db_dir).expanduser().resolve()
        self._raw: dict[str, bytes] = {}
        self._fmf: dict[str, Any] = {}

    def _read_raw(self, filename: str) -> bytes:
        if filename not in self._raw:
            path = self.db_dir / filename
            _require(path.is_file(), f"missing database file: {filename}")
            self._raw[filename] = path.read_bytes()
        return self._raw[filename]

    def _archive(self, filename: str) -> tuple[bytes, Any]:
        if filename not in self._fmf:
            raw = self._read_raw(filename)
            _offset, info = evo.parse_fmf(raw, filename)
            self._fmf[filename] = info
            self._raw[filename] = raw
        return self._raw[filename], self._fmf[filename]

    def scan_database(self) -> dict[str, dict[str, Any]]:
        paths = sorted(self.db_dir.glob("*.dat"))
        _require(bool(paths), "database directory contains no .dat files")
        return {path.name: evo.scan_dat(path).to_dict() for path in paths}

    def member_names(self, filename: str) -> list[str]:
        _raw, info = self._archive(filename)
        return [member["path"] for member in info.members]

    def read_member(self, filename: str, member_path: str) -> bytes:
        raw, info = self._archive(filename)
        member = next((m for m in info.members if m["path"] == member_path), None)
        _require(member is not None, f"{filename}: missing member {member_path}")
        assert member is not None
        start = info.base + member["offset"]
        frame = raw[start:start + member["packed_size"]]
        _require(len(frame) == member["packed_size"], f"{member_path}: truncated packed member")
        try:
            payload, consumed = w2.decompress_region(frame)
        except w2.ContainerError as exc:
            raise DB2700Error(f"{member_path}: invalid Zstd member frame: {exc}") from exc
        _require(consumed == len(frame), f"{member_path}: trailing bytes after member frame")
        _require(len(payload) == member["size"],
                 f"{member_path}: unpacked size {len(payload)} != directory size {member['size']}")
        return payload

    def table_payload(self, filename: str, table_id: int) -> bytes:
        member_path = f"{Path(filename).stem}/table_{table_id}.dat"
        return self.read_member(filename, member_path)

    def language_member_path(self, table_id: int, language_id: int = 8) -> str:
        return f"lang_db/{language_id}_{table_id}.dat"

    def language_table(self, table_id: int, language_id: int = 8, *,
                       include_rows: bool = True) -> dict[str, Any]:
        member_path = self.language_member_path(table_id, language_id)
        payload = self.read_member("lang_db.dat", member_path)
        header = inner_table_header(payload, member_path)
        declared = header["declared_rows_u32_at_8"]
        candidates = candidate_strings(payload)
        if table_id == 9:
            _require(len(candidates) == declared * 2,
                     f"{member_path}: expected two name-shaped candidates per nation row")
            selected = candidates[::2]
            selection = "alternating candidates; the second candidate is intra-row text-shaped data"
        else:
            selected = _strictly_increasing_rows(candidates)
            selection = "longest strictly increasing key subsequence in physical order"
        keys = [key for _offset, key, _text in selected]
        _require(all(first < second for first, second in zip(keys, keys[1:])),
                 f"{member_path}: selected keys are not strictly increasing")
        unresolved = max(0, declared - len(selected))
        if table_id in (9, 21, 25):
            _require(len(selected) == declared,
                     f"{member_path}: selected {len(selected)} rows != declared {declared}")
        if table_id == 3:
            _require(unresolved <= 5,
                     f"{member_path}: too many unresolved name rows ({unresolved})")
        result: dict[str, Any] = {
            "member_path": member_path,
            **header,
            "candidate_count": len(candidates),
            "selected_row_count": len(selected),
            "unresolved_declared_rows": unresolved,
            "selection_method": selection,
            "candidate_layout": "key u32 at +0; byte length u32 at +4; UTF-8 text at +8",
            "semantic_status": "row starts and selected keys are structural; field meanings remain opaque",
        }
        if include_rows:
            rows = []
            for ordinal, (start, uid, primary) in enumerate(selected):
                end = selected[ordinal + 1][0] if ordinal + 1 < len(selected) else len(payload)
                strings = _strings_in_range(payload, start, end)
                if primary not in strings:
                    strings.insert(0, primary)
                rows.append({
                    "ordinal": ordinal,
                    "uid": uid,
                    "primary_text": primary,
                    "text_candidates": strings[:12],
                    "member_payload_offset": start,
                    "next_selected_offset": end,
                    "span_bytes": end - start,
                })
            result["rows"] = rows
        return result

    def lookup_language_uid(self, uid: int, table_id: int,
                            language_id: int = 8) -> dict[str, Any]:
        table = self.language_table(table_id, language_id, include_rows=True)
        row = next((item for item in table["rows"] if item["uid"] == uid), None)
        _require(row is not None,
                 f"UID {uid} was not selected in lang_db/{language_id}_{table_id}.dat")
        assert row is not None
        return row

    def inspect_ordinal(self, filename: str, table_id: int, width: int,
                        ordinal_offset: int) -> dict[str, Any]:
        payload = self.table_payload(filename, table_id)
        return inspect_ordinal_table(payload, f"{filename}:table_{table_id}", width, ordinal_offset)

    def zstd_prefix(self, filename: str, capture: int) -> bytes:
        raw = self._read_raw(filename)
        start = raw.find(ZSTD_MAGIC, 0, 64)
        _require(start >= 0, f"{filename}: Zstd frame missing")
        return evo.inflate_head(raw, start, capture)

    def history_offsets(self, filename: str, grid: int) -> list[int]:
        raw = self._read_raw(filename)
        _require(raw[:6] == TADC_MAGIC, f"{filename}: bad TADC magic")
        fast = w2.parse_seek_table_fast(raw[8:])
        payload = bytearray()
        for frame, entry in zip(fast["frames"], fast["entries"]):
            plain, consumed = w2.decompress_region(frame)
            _require(consumed == entry["csize"] and len(plain) == entry["dsize"],
                     f"{filename}: TADC frame size mismatch")
            payload.extend(plain)
        _require(len(payload) % 4 == 0, f"{filename}: history offset stream is not u32 aligned")
        return list(struct.unpack("<" + "I" * (len(payload) // 4), payload))

    def inspect_known(self) -> dict[str, Any]:
        files = self.scan_database()
        required = set(THIRTEEN_DAT)
        _require(required.issubset(files), f"missing database files: {sorted(required - set(files))}")
        ordinal_checks = {
            f"{filename}:table_{table_id}": self.inspect_ordinal(filename, table_id, width, offset)
            for filename, (table_id, width, offset) in VERIFIED_ORDINAL_TABLES.items()
        }
        client_competition = self.inspect_ordinal(
            "client_db.dat", *VERIFIED_CLIENT_COMPETITION_TABLE)
        language_stats = {
            str(table_id): self.language_table(table_id, include_rows=False)
            for table_id in VERIFIED_LANGUAGE_TABLES
        }
        row_count_checks = {}
        for table_id, label in ((3, "club"), (21, "stadium"), (25, "competition")):
            declared = language_stats[str(table_id)]["declared_rows_u32_at_8"]
            server = inner_table_header(self.table_payload("server_db.dat", table_id),
                                        f"server_db.dat:table_{table_id}")["declared_rows_u32_at_8"]
            client = inner_table_header(self.table_payload("client_db.dat", table_id),
                                        f"client_db.dat:table_{table_id}")["declared_rows_u32_at_8"]
            _require(server == client == declared, f"{label} declared row counts differ")
            row_count_checks[label] = declared
        nation = {
            "language_rows": language_stats["9"]["declared_rows_u32_at_8"],
            "server_rows": inner_table_header(self.table_payload("server_db.dat", 9),
                                              "server_db.dat:table_9")["declared_rows_u32_at_8"],
            "client_rows": inner_table_header(self.table_payload("client_db.dat", 9),
                                              "client_db.dat:table_9")["declared_rows_u32_at_8"],
        }
        _require(nation["server_rows"] == nation["client_rows"] == nation["language_rows"] * 2,
                 "nation row-count relationship changed from the observed 2:1")
        history = {}
        for filename, grid in VERIFIED_HISTORY_GRIDS.items():
            values = self.history_offsets(filename, grid)
            history[filename] = inspect_history_offsets(values, grid)
        indexes = {}
        for filename in VERIFIED_HISTORY_INDEXES:
            indexes[filename] = inspect_history_index(self.zstd_prefix(filename, 8 << 20), filename)
        return {
            "schema_version": 1,
            "scope": "offline read-only FM27 2700_fm structural evidence",
            "semantic_policy": "unknown fields remain opaque; only byte-checked invariants are reported",
            "files": files,
            "verified_ordinal_tables": ordinal_checks | {"client_db.dat:table_25": client_competition},
            "language_table_stats": language_stats,
            "cross_file_row_count_checks": row_count_checks,
            "nation_table_count_relationship": nation,
            "history_offset_grids": history,
            "history_index_summaries": indexes,
        }


def _fixture_fmf(root_name: str, members: dict[str, bytes]) -> bytes:
    shell = DAT_MAGIC + struct.pack("<HI", 0x0FA0, 0)
    entries = []
    body = bytearray()
    offset = 0
    for name, payload in members.items():
        frame = w2.compress_frame(payload)
        entries.append({
            "name": Path(name).stem,
            "ext": Path(name).suffix,
            "offset": offset,
            "packed_size": len(frame),
            "size": len(payload),
            "t1": 0,
            "t2": 0,
        })
        body.extend(frame)
        offset += len(frame)
    tree = {
        "name": root_name,
        "files": entries,
        "subdirs": [],
    }
    directory = w2.compress_frame(w2.serialize_directory_tree(tree))
    base_rel = 17
    data_rel = base_rel + offset
    return shell + FMF_MAGIC + struct.pack("<QQ", data_rel, base_rel) + b"\0" + bytes(body) + FMF_MAGIC + directory


def _fixture_language_member() -> bytes:
    rows = bytearray()
    for index, name in enumerate(("Alpha", "Beta")):
        raw = name.encode("utf-8")
        rows += struct.pack("<II", 100 + index, len(raw)) + raw
    return DAT_MAGIC + struct.pack("<HI", 0x0FA0, 2) + bytes(rows)


def _fixture_ordinal_member() -> bytes:
    rows = bytearray()
    for ordinal in range(2):
        rows += struct.pack("<I", ordinal) + b"\0\0"
    return DAT_MAGIC + struct.pack("<HI", 0x0FA0, 2) + bytes(rows)


def run_offline_checks() -> dict[str, Any]:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "server_db.dat").write_bytes(_fixture_fmf(
            "server_db", {"table_21.dat": _fixture_ordinal_member()}))
        (root / "lang_db.dat").write_bytes(_fixture_fmf(
            "lang_db", {"8_21.dat": _fixture_language_member()}))
        reader = DB2700Reader(root)
        scanned = reader.scan_database()
        if {name: item["family"] for name, item in scanned.items()} != {
                "server_db.dat": "FMF", "lang_db.dat": "FMF"}:
            raise DB2700Error("synthetic database families were not classified correctly")
        ordinal = reader.inspect_ordinal("server_db.dat", 21, 6, 0)
        if ordinal["ordinal_matches"] != 2 or ordinal["trailing_bytes_after_stride_records"] != 0:
            raise DB2700Error("synthetic ordinal invariant failed")
        language = reader.language_table(21, include_rows=True)
        if language["selected_row_count"] != 2:
            raise DB2700Error("synthetic language row selection failed")
        if [row["uid"] for row in language["rows"]] != [100, 101]:
            raise DB2700Error("synthetic language UID selection failed")
        payload = b"before" + "Alpha".encode("utf-8") + b"\0\0" + struct.pack("<II", 100, 100)
        join = find_name_uid_pair(payload, 100, "Alpha")
        if join["match_count"] != 1:
            raise DB2700Error("synthetic name-to-UID-pair join failed")
        history = inspect_history_offsets([0, 44, 44, 88], 44)
        if history["u32_pairs"] != 2:
            raise DB2700Error("synthetic history offset grid failed")
        index_payload = struct.pack("<II", 3, 7)
        index_payload += struct.pack("<II", 10, 1) + struct.pack("<II", 20, 2)
        index_payload += struct.pack("<I", 9)
        index = inspect_history_index(index_payload, "synthetic")
        if index["decoded_pair_count"] != 2:
            raise DB2700Error("synthetic history index failed")
        return {"files": len(scanned), "ordinal_rows": 2, "language_rows": 2,
                "validation_scope": "synthetic offline fixture"}


def selftest(verbose: bool = True) -> int:
    result = run_offline_checks()
    if verbose:
        print("DB2700 reader selftest: PASS; " +
              ", ".join(f"{key}={value}" for key, value in result.items()))
    return 0


def _inside(path: Path, parent: Path) -> bool:
    return path == parent or parent in path.parents


def inspect(db_dir: Path | None, output: Path | None) -> dict[str, Any]:
    reader = DB2700Reader(db_dir)
    result = reader.inspect_known()
    if output is not None:
        destination = output.expanduser().resolve()
        if _inside(destination, reader.db_dir):
            raise DB2700Error("output directory must be outside the read-only database directory")
        game_setting = os.environ.get("FM27_GAME_DIR")
        if game_setting and _inside(destination, Path(game_setting).expanduser().resolve()):
            raise DB2700Error("output directory must be outside the read-only game directory")
        destination.mkdir(parents=True, exist_ok=True)
        (destination / "structural_summary.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selftest", action="store_true")
    parser.add_argument("--inspect", action="store_true")
    parser.add_argument("--db-dir", type=Path)
    parser.add_argument("--output", type=Path, default=cfg.WORK_DIR / "db2700")
    parser.add_argument("--table", type=int)
    parser.add_argument("--uid", type=int)
    parser.add_argument("--language", type=int, default=8)
    args = parser.parse_args()
    if args.selftest:
        return selftest()
    try:
        if args.inspect:
            result = inspect(args.db_dir, args.output)
            print(f"DB2700 inspection: PASS; files={len(result['files'])}, "
                  f"ordinal_checks={len(result['verified_ordinal_tables'])}, "
                  f"output={args.output.resolve() if args.output else None}")
            return 0
        if args.table is not None and args.uid is not None:
            reader = DB2700Reader(args.db_dir)
            row = reader.lookup_language_uid(args.uid, args.table, args.language)
            print(json.dumps({"table_id": args.table, "language_id": args.language, **row},
                             ensure_ascii=False, indent=2))
            return 0
        parser.error("--selftest or --inspect or --table plus --uid is required")
    except (OSError, ValueError, cfg.ConfigurationError, zstandard.ZstdError,
            w2.ContainerError, evo.ScannerError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
