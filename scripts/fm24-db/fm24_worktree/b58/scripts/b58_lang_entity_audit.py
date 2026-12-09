#!/usr/bin/env python3
"""b58: language-layer identity join audit for FM24 non-person tables (read-only).

What this proves and what it does not
------------------------------------
For each table it answers three separate questions and keeps the answers apart:

  1. ``client_payload``   - does the shipped client_db payload have a verified
                            row count / byte size / framing?
  2. ``identity_join``    - do the localised language-layer row keys equal the
                            identities actually stored in the client payload?
  3. ``name_content``     - what do the localised strings contain, per language?

A successful join proves the language layer and the client table describe the
*same entities*, keyed by identity. It does NOT prove which schema entity the
table number denotes, and it does NOT prove any client-side byte offset holds
a name (names are stored in the language layer, not in the row).

Exit codes: 0 all requested tables audited, 1 a check failed, 2 usage/fatal.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import struct
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
for candidate in (ROOT / "scripts", Path(r"<work-root>/tools/python")):
    if candidate.is_dir() and str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))

import modding_read_dbdat as dbdat  # noqa: E402
import lang_update_layer as langlayer  # noqa: E402

DEFAULT_SOURCE_ROOT = Path(r"<steam-lib>/steamapps/common/Football Manager 2024")
DAT_MAGIC = b"\x03\x01tad."

# Tables this task is allowed to talk about (b57 people / b59 wire excluded).
DEFAULT_TABLES = (19, 22, 23, 35, 47, 56)

# Known client row layouts, each independently established earlier. Only used
# to label offsets; the identity join itself never trusts these.
KNOWN_LAYOUTS: dict[int, dict[str, Any]] = {
    56: {"header": 14, "stride": 13, "identity_offset": 4, "ordinal_offset": 0,
         "evidence": "b58 table56 audit: 14 + 6*13 + 8 = 100"},
    23: {"header": 14, "stride": 14, "identity_offset": 5, "ordinal_offset": 1,
         "evidence": "b46 small tables: 14 + 278*14 + 8 = 3914"},
    35: {"header": 14, "stride": 15, "identity_offset": 6, "ordinal_offset": 2,
         "evidence": "b46 small tables: 14 + 890*15 + 8 = 13372"},
}

# Localised name slots per language row, from LANG_LAYER.md's slot grammars.
# Values are counts of string slots only (the "s"/count slots are excluded).
NAME_SLOT_HINT: dict[int, int] = {
    0: 2, 2: 2, 3: 6, 5: 3, 6: 2, 7: 2, 9: 3, 19: 1, 21: 2,
    23: 3, 25: 3, 35: 1, 47: 2, 56: 2,
}


# --------------------------------------------------------------------------
# archive access
# --------------------------------------------------------------------------
def resolve_dirs(source_root: Path) -> tuple[Path, Path]:
    root = source_root.resolve()
    for db in (root / "data" / "database" / "db", root):
        cur, base = db / "2430" / "2430_fm", db / "2400" / "2400_fm"
        if cur.is_dir() and base.is_dir():
            return cur, base
    if root.name == "2430_fm" and root.is_dir():
        base = root.parents[1] / "2400" / "2400_fm"
        if base.is_dir():
            return root, base
    raise FileNotFoundError(f"cannot locate 2430_fm/2400_fm below {source_root}")


class Archive:
    """Lazily decompress members of one tad./FMF container."""

    def __init__(self, path: Path):
        self.path = path
        self._data, self._layout = dbdat._read_archive(path)
        self._cache: dict[str, bytes] = {}
        self.entries = {e["path"].rsplit("/", 1)[-1]: e for e in self._layout["entries"]}

    def has(self, name: str) -> bool:
        return name in self.entries

    def read(self, name: str) -> bytes:
        if name not in self._cache:
            entry = self.entries[name]
            self._cache[name] = dbdat._decompress_entry(
                self._data, self._layout["data_base"], entry)
        return self._cache[name]

    def table_names(self) -> dict[int, str]:
        out = {}
        for name in self.entries:
            if name.startswith("table_") and name.endswith(".dat"):
                try:
                    out[int(name[6:-4])] = name
                except ValueError:
                    pass
        return out

    def language_files(self, table_id: int) -> dict[int, str]:
        suffix = f"_{table_id}.dat"
        out = {}
        for name in self.entries:
            if name.endswith(suffix):
                head = name[: -len(suffix)]
                try:
                    out[int(head)] = name
                except ValueError:
                    pass
        return out


def payload_header(raw: bytes) -> tuple[int, int]:
    if len(raw) < 12 or raw[:6] != DAT_MAGIC:
        raise ValueError("unexpected tad. payload magic")
    version, count = struct.unpack_from("<HI", raw, 6)
    return version, count


# --------------------------------------------------------------------------
# language row parsing
# --------------------------------------------------------------------------
def parse_language_rows(raw: bytes) -> dict[str, Any]:
    """Best-effort parse using lang_update_layer's verified table grammars."""
    version, count = payload_header(raw)
    if count == 0:
        return {"version": version, "count": 0, "rows": [], "parse": "empty"}
    table_id = None
    return {"version": version, "count": count, "rows": [], "parse": "pending",
            "_raw": raw, "_table_id": table_id}


def walk_language(raw: bytes, table_id: int) -> tuple[list[dict[str, Any]] | None, str]:
    version, count = payload_header(raw)
    if count == 0:
        return [], "empty"
    rows = langlayer.grammar_walk(raw, table_id)
    if rows is not None:
        return rows, "exact"
    rows = _walk_agreement_style(raw, count)
    if rows is not None:
        return rows, "exact(name_short_flag_flag)" if table_id == 56 else "exact(fallback)"
    return None, "no_grammar_or_mismatch"


def _walk_agreement_style(raw: bytes, count: int) -> list[dict[str, Any]] | None:
    """u32 dbid | str A | u8 FF | str B | u8 FF | u8 variants, whole-payload exact.

    Verified on every shipped agreement (table 56) language file. It is a
    general two-name-slot shape, not agreement-specific semantics.
    """
    end = len(raw)
    pos = 12
    rows = []

    def take_str(p: int) -> tuple[int, str | None] | None:
        if p + 4 > end:
            return None
        n = struct.unpack_from("<I", raw, p)[0]
        if n == 0xFFFFFFFF:
            return p + 4, None
        if n > 4096 or p + 4 + n > end:
            return None
        try:
            text = raw[p + 4:p + 4 + n].decode("utf-8")
        except UnicodeDecodeError:
            return None
        return p + 4 + n, text

    for index in range(count):
        start = pos
        if pos + 4 > end:
            return None
        dbid = struct.unpack_from("<I", raw, pos)[0]
        pos += 4
        first = take_str(pos)
        if first is None or pos + 1 > end:
            return None
        pos, name = first
        flag1 = raw[pos]
        pos += 1
        second = take_str(pos)
        if second is None or pos + 2 > end:
            return None
        pos, short = second
        flag2 = raw[pos]
        variants = raw[pos + 1]
        pos += 2
        variant_list = []
        for _ in range(variants):
            got = take_str(pos)
            if got is None or got[0] + 3 > end:
                return None
            pos, text = got
            variant_list.append({"text": text, "flags": raw[pos:pos + 3].hex()})
            pos += 3
        rows.append({
            "offset": start,
            "dbid": dbid,
            "fields": [
                {"kind": "str", "text": name, "offset": start + 4},
                {"kind": "s", "value": flag1},
                {"kind": "str", "text": short},
                {"kind": "s", "value": flag2},
            ],
            "variants": variant_list,
        })
    if pos != end:
        return None
    return rows


def string_slots(row: dict[str, Any]) -> list[str | None]:
    return [f.get("text") for f in row["fields"] if f["kind"] == "str"]


# --------------------------------------------------------------------------
# identity join
# --------------------------------------------------------------------------
def find_identities(payload: bytes, start: int, ids: list[int]) -> dict[str, Any]:
    """Locate each language key as a little-endian u32 inside the payload.

    Keys must appear in ascending payload order. Reporting the observed offsets
    lets us distinguish a fixed-stride layout from a variable-length one
    instead of asserting either.
    """
    cursor = start
    offsets: list[int] = []
    missing: list[int] = []
    for dbid in ids:
        if not 0 < dbid < 0x80000000:
            missing.append(dbid)
            continue
        needle = struct.pack("<I", dbid)
        found = payload.find(needle, cursor)
        if found < 0:
            missing.append(dbid)
            continue
        offsets.append(found)
        cursor = found + 4

    result: dict[str, Any] = {
        "keys_total": len(ids),
        "keys_found": len(offsets),
        "keys_missing": len(missing),
        "missing_sample": missing[:8],
        "matched": len(offsets) == len(ids),
    }
    if len(offsets) > 2:
        deltas = [offsets[i + 1] - offsets[i] for i in range(len(offsets) - 1)]
        common = collections.Counter(deltas).most_common(3)
        result["offset_deltas_top"] = [[d, n] for d, n in common]
        result["uniform_stride"] = len(common) == 1 and common[0][1] == len(deltas)
        result["observed_stride"] = common[0][0] if result["uniform_stride"] else None
        result["row_lengths_top"] = [[d, n] for d, n in
                                     collections.Counter(deltas).most_common(8)]
    return result


def probe_nation_field(payload: bytes, walk: dict[str, Any],
                       names: dict[int, str | None],
                       nation_count: int | None = None) -> dict[str, Any]:
    """Describe the u32 at row_start+1 and how rows group by its value.

    ``names`` maps row *index* to the localised name for that row. The grouping
    is reported as an observation; whether the value is a nation row ordinal
    must be corroborated elsewhere (geography / known subdivision counts).
    """
    starts = walk.get("_starts") or []
    values: list[int] = []
    groups: dict[int, list[str]] = collections.defaultdict(list)
    in_range = 0
    for index, start in enumerate(starts):
        body = payload[start:walk["_ends"][index] - 12]
        if len(body) < 5:
            continue
        value = struct.unpack_from("<I", body, 1)[0]
        values.append(value)
        if nation_count and value < nation_count:
            in_range += 1
        label = names.get(index)
        if label and (not nation_count or value < nation_count):
            groups[value].append(label)
    if not values:
        return {"status": "no_candidate"}
    ordered = sorted(groups.items(), key=lambda kv: -len(kv[1]))
    return {
        "status": "observed_field_grouping",
        "candidate_offset": "row_start + 1",
        "candidate_width": 4,
        "rows_with_leading_zero_byte": sum(1 for s in starts if payload[s] == 0),
        "rows_examined": len(values),
        "distinct_values": len(set(values)),
        "max_value": max(values),
        "values_below_nation_count": in_range,
        "group_count_distribution": [[v, n] for v, n in
                                     collections.Counter(
                                         len(g) for g in groups.values()).most_common(8)],
        "largest_groups": [
            {"value": value, "members": len(members), "sample": members[:6]}
            for value, members in ordered[:12]
        ],
        "claim": "none - grouping described only; nation semantics NOT proven here",
    }


def nation_row_count(lang_base: "Archive", language_id: int) -> int | None:
    """Number of rows in the nation name table (table_9) for one language."""
    names = lang_base.language_files(9)
    if language_id not in names:
        return None
    try:
        rows, _ = walk_language(lang_base.read(names[language_id]), 9)
    except (ValueError, KeyError):
        return None
    return len(rows) if rows else None


def variable_row_walk(payload: bytes, ids: list[int], start: int,
                      min_prefix: int = 0) -> dict[str, Any]:
    """Walk variable-length rows anchored by doubled-u32 identities.

    Each row ends with `u32 identity | u32 identity`; the next row starts right
    after it. Row lengths are measured, never assumed. `start` is the payload
    offset where row 0 begins, which the caller must establish.
    """
    cursor = start
    offsets: list[int] = []
    for dbid in ids:
        if not 0 < dbid < 0x80000000:
            return {"matched": False, "reason": f"invalid key {dbid}"}
        found = payload.find(struct.pack("<I", dbid), cursor)
        if found < 0:
            return {"matched": False,
                    "reason": f"key {dbid} not found after {cursor}",
                    "keys_found": len(offsets)}
        if payload[found:found + 4] != payload[found + 4:found + 8]:
            return {"matched": False,
                    "reason": f"identity not doubled at {found}",
                    "keys_found": len(offsets)}
        offsets.append(found)
        cursor = found + 8

    starts = [start] + [offsets[i] + 8 for i in range(len(offsets) - 1)]
    ends = [off + 8 for off in offsets]
    lengths = [ends[i] - starts[i] for i in range(len(offsets))]
    ordinal_ok = sum(1 for i in range(len(offsets))
                     if struct.unpack_from("<I", payload, ends[i] - 12)[0] == i)
    tail = len(payload) - ends[-1]
    # The measured start offset is whatever the caller supplied; if the first
    # row appears shorter than every other row, the real start is earlier.
    return {
        "matched": True,
        "start_offset": start,
        "keys_found": len(offsets),
        "row_length_min": min(lengths),
        "row_length_max": max(lengths),
        "row_length_counts": [[v, n] for v, n in
                              collections.Counter(lengths).most_common(12)],
        "first_row_length": lengths[0],
        "contiguous": all(ends[i] == starts[i + 1] for i in range(len(offsets) - 1)),
        "final_end": ends[-1],
        "payload_end": len(payload),
        "trailing_bytes_after_last_row": tail,
        "ordinal_at_minus12": ordinal_ok,
        "uniform_stride": len(set(lengths)) == 1,
        "_starts": starts,
        "_ends": ends,
    }


def solve_row_start(payload: bytes, ids: list[int], header: int,
                    search: int = 40) -> dict[str, Any]:
    """Find the payload offset where row 0 really starts.

    A fixed generic header is often wrong for variable-row tables. We scan a
    small window and keep the offset whose walk is contiguous and leaves the
    smallest trailing remainder, so the reported layout is measured.
    """
    best: dict[str, Any] | None = None
    alternatives: list[dict[str, Any]] = []
    for start in range(max(header - search, 12), header + search + 1):
        walk = variable_row_walk(payload, ids, start)
        if not walk.get("matched") or not walk.get("contiguous"):
            continue
        if walk["final_end"] > len(payload):
            continue
        starts, ends = walk["_starts"], walk["_ends"]
        # Prefer a start offset that makes EVERY row begin with a zero byte and
        # that leaves the smallest trailing remainder. This is a structural
        # criterion only; it does not assign meaning to the leading byte.
        leading_zeros = sum(1 for s in starts if payload[s] == 0)
        key = (walk["trailing_bytes_after_last_row"],
               len(starts) - leading_zeros,
               walk["first_row_length"] > walk["row_length_min"])
        alternatives.append({"start_offset": start,
                             "first_row_length": walk["first_row_length"],
                             "trailing": walk["trailing_bytes_after_last_row"],
                             "leading_zero_rows": leading_zeros})
        if best is None or key < best[0]:
            best = (key, start, walk)
    if best is None:
        return {"solved": False}
    walk = best[2]
    solved = {"solved": True, "start_offset": best[1],
              **{k: v for k, v in walk.items() if not k.startswith("_")}}
    solved["candidate_start_offsets"] = [
        a for a in alternatives if a["start_offset"] != best[1]][:6]
    return solved


# --------------------------------------------------------------------------
# audit one table
# --------------------------------------------------------------------------
def audit_table(table_id: int, client: Archive, lang_base: Archive,
                lang_update: Archive | None, languages: list[int] | None,
                sample_rows: int) -> dict[str, Any]:
    out: dict[str, Any] = {"table_id": table_id}
    names = client.table_names()
    if table_id not in names:
        out["error"] = "table not present in client_db"
        return out

    raw = client.read(names[table_id])
    version, count = payload_header(raw)
    known = KNOWN_LAYOUTS.get(table_id)
    size = len(raw)
    stride = None
    if count:
        for candidate in range(1, 2049):
            if known and known.get("header"):
                header = known["header"]
            else:
                header = 14
            if header + count * candidate + 8 == size:
                stride = candidate
                break
    out["client_payload"] = {
        "entry": names[table_id],
        "payload_version": version,
        "record_count": count,
        "payload_size": size,
        "payload_sha256": hashlib.sha256(raw).hexdigest(),
        "arithmetic_stride": stride,
        "known_layout": known,
        "framing_note": ("fixed stride by exact arithmetic" if stride
                         else "no fixed stride by exact arithmetic"),
    }

    # ---- language layers ------------------------------------------------
    base_files = lang_base.language_files(table_id)
    update_files = lang_update.language_files(table_id) if lang_update else {}
    scan = languages or sorted(base_files)
    out["language_files"] = {
        "base_present": len(base_files),
        "update_present": len(update_files),
        "base_language_ids": sorted(base_files),
    }

    per_language: dict[str, Any] = {}
    ids_by_language: dict[int, list[int]] = {}
    rows_by_language: dict[int, list[dict[str, Any]]] = {}
    name_slot_counts: dict[int, int] = collections.Counter()
    parse_errors: list[str] = []
    empty_languages: list[int] = []
    for lang_id in scan:
        if lang_id not in base_files:
            continue
        try:
            rows, status = walk_language(lang_base.read(base_files[lang_id]), table_id)
        except (ValueError, UnicodeDecodeError) as exc:
            parse_errors.append(f"{lang_id}: {exc}")
            continue
        if rows is None:
            parse_errors.append(f"{lang_id}: grammar mismatch")
            continue
        if not rows:
            empty_languages.append(lang_id)
            continue
        keys = [r["dbid"] for r in rows]
        ids_by_language[lang_id] = keys
        rows_by_language[lang_id] = rows
        slots = [string_slots(r) for r in rows]
        width = max(len(s) for s in slots) if slots else 0
        populated = [sum(1 for s in slots if len(s) > i and s[i]) for i in range(width)]
        name_slot_counts[width] += 1
        entry = {
            "label": langlayer.language_label(lang_id),
            "row_count": len(rows),
            "status": status,
            "string_slot_count": width,
            "slot_population": populated,
            "distinct_first_names": len({s[0] for s in slots if s and s[0]}),
            "samples": [[r["dbid"], (s[0] if s else None)] for r, s in
                        list(zip(rows, slots))[:sample_rows]],
        }
        per_language[str(lang_id)] = entry
    out["language_layer"] = {
        "per_language": per_language,
        "parse_errors": parse_errors[:10],
        "empty_languages": empty_languages,
        "string_slot_widths": dict(name_slot_counts),
    }

    # ---- identity join --------------------------------------------------
    reference = None
    reference_lang = None
    for preferred in (8, 1000002, 21):
        if preferred in ids_by_language:
            reference = ids_by_language[preferred]
            reference_lang = preferred
            break
    if reference is None and ids_by_language:
        reference_lang = sorted(ids_by_language)[0]
        reference = ids_by_language[reference_lang]

    if reference:
        start = (known or {}).get("header", 14)
        join = find_identities(raw, start, reference)
        out["identity_join"] = join
        if not join.get("uniform_stride") and join.get("matched"):
            solved = solve_row_start(raw, reference, start)
            out["variable_row_walk"] = solved
            if solved.get("solved"):
                walk = variable_row_walk(raw, reference, solved["start_offset"])
                ref_rows = rows_by_language.get(reference_lang, [])
                names = {index: (string_slots(r)[0] if string_slots(r) else None)
                         for index, r in enumerate(ref_rows)}
                out["variable_row_walk"]["nation_field_probe"] = probe_nation_field(
                    raw, walk, names,
                    nation_row_count(lang_base, reference_lang))
        # Cross-language key-set agreement: same entities across languages?
        mismatched = {str(lid): len(set(keys) ^ set(reference))
                      for lid, keys in ids_by_language.items()
                      if set(keys) != set(reference)}
        out["cross_language_key_sets"] = {
            "languages_compared": len(ids_by_language),
            "languages_with_different_key_set": mismatched or 0,
        }
    else:
        out["identity_join"] = {"error": "no language-layer rows to join"}
        out["cross_language_key_sets"] = {"languages_compared": 0}

    # ---- verdict --------------------------------------------------------
    slot_widths = set(name_slot_counts)
    out["verdict"] = {
        "framing": ("fixed stride by exact arithmetic" if stride
                    else "NOT fixed - rows may be variable length"),
        "identity_join_proven": bool(out["identity_join"].get("matched")),
        "names_live_in_language_layer": bool(ids_by_language),
        "name_slot_width": sorted(slot_widths),
        "expected_name_slots_from_prior_grammar": NAME_SLOT_HINT.get(table_id),
    }
    return out


# --------------------------------------------------------------------------
# selftest
# --------------------------------------------------------------------------
def synth_client(count: int, stride: int, header: int = 14) -> bytes:
    body = b"".join(
        struct.pack("<I", i) + b"\x00" + struct.pack("<II", i + 1, i + 1)
        + bytes(stride - 13) for i in range(count))
    return DAT_MAGIC + struct.pack("<HI", 3569, count) + bytes(header - 12) + body + bytes(8)


def synth_lang(rows: list[tuple[int, str]], extra_slots: int = 1) -> bytes:
    out = bytearray(DAT_MAGIC + struct.pack("<HI", 3569, len(rows)))
    for dbid, name in rows:
        out += struct.pack("<I", dbid)
        for _ in range(extra_slots + 1):
            data = (name if _ == 0 else "").encode()
            out += struct.pack("<I", len(data)) + data + b"\xff"
        out += b"\x00"
    return bytes(out)


def selftest() -> int:
    failures: list[str] = []

    def expect(label: str, ok: bool) -> None:
        print(f"[{'PASS' if ok else 'FAIL'}] {label}")
        if not ok:
            failures.append(label)

    payload = synth_client(4, 14)
    version, count = payload_header(payload)
    expect("synth header", (version, count) == (3569, 4))
    expect("synth 14-byte stride", 14 + count * 14 + 8 == len(payload))

    join = find_identities(payload, 14, [1, 2, 3, 4])
    expect("join finds all keys", join["matched"] and join["keys_found"] == 4)
    expect("join reports uniform stride", join["uniform_stride"]
           and join["observed_stride"] == 14)

    missing = find_identities(payload, 14, [1, 2, 3, 99])
    expect("join reports missing key", not missing["matched"]
           and missing["keys_missing"] == 1)

    lang = synth_lang([(1, "Replay"), (2, "First Leg")])
    expect("lang header count", payload_header(lang)[1] == 2)

    empty = DAT_MAGIC + struct.pack("<HI", 3569, 0)
    expect("empty payload parses as zero rows", payload_header(empty)[1] == 0)

    # A variable-length table must NOT be reported as uniform. Build rows whose
    # padding genuinely differs (13, 20, 31 bytes) around the same identities.
    ragged = bytearray(DAT_MAGIC + struct.pack("<HI", 3569, 3))
    for index, pad in enumerate((13, 20, 31)):
        ragged += struct.pack("<II", index + 1, index + 1) + bytes(pad)
    ragged += bytes(8)
    variable = find_identities(bytes(ragged), 12, [1, 2, 3])
    expect("ragged offsets are not uniform",
           variable["matched"] and not variable["uniform_stride"])

    print(f"\nselftest: {len(failures)} failure(s)")
    return 0 if not failures else 1


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    parser = argparse.ArgumentParser(
        description="Audit the language-layer identity join for FM24 "
                    "non-person tables (read-only).")
    parser.add_argument("--source-root", default=str(DEFAULT_SOURCE_ROOT))
    parser.add_argument("--table", type=int, action="append",
                        help="table id to audit (repeatable); default "
                             f"{list(DEFAULT_TABLES)}")
    parser.add_argument("--language", type=int, action="append",
                        help="restrict to these language ids (repeatable)")
    parser.add_argument("--limit", type=int, default=4,
                        help="named samples printed per language")
    parser.add_argument("--out", default=None,
                        help="JSON path inside this worktree")
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args()

    if args.selftest:
        return selftest()

    try:
        client_dir, base_dir = resolve_dirs(Path(args.source_root))
        client = Archive(client_dir / "client_db.dat")
        lang_base = Archive(base_dir / "lang_db.dat")
        lang_update = Archive(client_dir / "lang_update_db.dat")
    except (FileNotFoundError, KeyError, ValueError, OSError) as exc:
        print(f"FATAL: {exc}", file=sys.stderr)
        return 2

    tables = args.table or list(DEFAULT_TABLES)
    report: dict[str, Any] = {
        "tool": "b58_lang_entity_audit.py",
        "generated_at": "2026-11-17",
        "scope": "language-layer identity join for non-person tables",
        "source_root": str(Path(args.source_root)),
        "client_db": str(client_dir / "client_db.dat"),
        "base_lang_db": str(base_dir / "lang_db.dat"),
        "tables": {},
        "legend": {
            "identity_join_proven": "language row keys appear in the client "
                                    "payload in ascending order as LE u32",
            "names_live_in_language_layer": "localised strings are in the "
                                            "language layer, not in the row",
            "uniform_stride": "observed key spacing is constant; False means the "
                              "table's rows are variable length",
        },
    }
    failed = 0
    for table_id in tables:
        try:
            report["tables"][str(table_id)] = audit_table(
                table_id, client, lang_base, lang_update,
                args.language, max(args.limit, 1))
        except (ValueError, KeyError, OSError) as exc:
            report["tables"][str(table_id)] = {"table_id": table_id,
                                               "error": f"{type(exc).__name__}: {exc}"}
            failed += 1

    text = json.dumps(report, ensure_ascii=False, indent=1)
    if args.out:
        out = Path(args.out)
        if not out.is_absolute():
            out = ROOT / out
        resolved = out.resolve()
        if not resolved.is_relative_to(ROOT.resolve()):
            print(f"FATAL: --out must stay inside {ROOT}", file=sys.stderr)
            return 2
        resolved.parent.mkdir(parents=True, exist_ok=True)
        resolved.write_text(text + "\n", encoding="utf-8")
        print(f"wrote {resolved}")
    else:
        print(text)

    for table_id, record in report["tables"].items():
        if "error" in record:
            print(f"table {table_id}: ERROR {record['error']}")
            continue
        join = record["identity_join"]
        verdict = record["verdict"]
        print(f"table {table_id}: rows={record['client_payload']['record_count']} "
              f"framing={verdict['framing']} "
              f"join={join.get('keys_found', 0)}/{join.get('keys_total', 0)} "
              f"uniform={join.get('uniform_stride')} "
              f"name_slots={verdict['name_slot_width']}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
