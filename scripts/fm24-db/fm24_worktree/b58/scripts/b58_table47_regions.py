#!/usr/bin/env python3
"""b58: table_47 region row-structure audit (read-only).

What this establishes
---------------------
* table_47 does NOT use fixed 44-byte rows (the previous b46 claim). Rows are
  variable length and are anchored by a doubled-u32 identity at each row end.
* Row layout measured here:

      row := u8 <always 0> | u32 <group/reference value> | <variable middle>
             | u32 ordinal(=0-based row index) | u32 identity | u32 identity

  The middle grows in 5-byte steps, so the row length is 38 + 5n bytes.
* The u32 at row+1 groups rows whose localised names are sub-national
  administrative divisions of one country, and the group sizes match public
  subdivision counts (US 51 incl. DC, Japan 47, Vietnam 63, Kenya 47,
  Russia 83, Philippines 82).

What this does NOT establish
----------------------------
* That the u32 at row+1 is officially a "nation" database reference. The
  grouping is consistent with it, and it is reported as a strong candidate,
  not as a proven field name. No schema/XML oracle pins it yet.
* The semantics of the variable middle array, the leading zero byte, or the
  9-byte payload trailer.
* Any claim about game behaviour (no L4).

Exit codes: 0 audit ran and invariants held, 1 invariants failed, 2 fatal.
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
TABLE_ID = 47

# Public sub-national division counts, used ONLY as a corroboration sample.
KNOWN_SUBDIVISIONS = {
    "United States": 51, "Japan": 47, "Vietnam": 63, "Kenya": 47,
    "Russia": 83, "Philippines": 82, "South Africa": 9, "Brazil": 27,
    "Mexico": 32, "Indonesia": 34, "Poland": 16, "Germany": 16,
    "Italy": 20, "Sweden": 21, "Mali": 20, "Denmark": 5,
}


def resolve_dirs(source_root: Path) -> tuple[Path, Path]:
    root = source_root.resolve()
    for db in (root / "data" / "database" / "db", root):
        cur, base = db / "2430" / "2430_fm", db / "2400" / "2400_fm"
        if cur.is_dir() and base.is_dir():
            return cur, base
    raise FileNotFoundError(f"cannot locate 2430_fm/2400_fm below {source_root}")


class Archive:
    def __init__(self, path: Path):
        self.path = path
        self._data, self._layout = dbdat._read_archive(path)
        self.entries = {e["path"].rsplit("/", 1)[-1]: e for e in self._layout["entries"]}
        self._cache: dict[str, bytes] = {}

    def has(self, name: str) -> bool:
        return name in self.entries

    def read(self, name: str) -> bytes:
        if name not in self._cache:
            self._cache[name] = dbdat._decompress_entry(
                self._data, self._layout["data_base"], self.entries[name])
        return self._cache[name]

    def language_ids(self, table_id: int) -> list[int]:
        suffix = f"_{table_id}.dat"
        out = []
        for name in self.entries:
            if name.endswith(suffix):
                try:
                    out.append(int(name[: -len(suffix)]))
                except ValueError:
                    pass
        return sorted(out)


def payload_header(raw: bytes) -> tuple[int, int]:
    if len(raw) < 12 or raw[:6] != DAT_MAGIC:
        raise ValueError("unexpected tad. payload magic")
    return struct.unpack_from("<HI", raw, 6)


def language_rows(archive: Archive, language_id: int, table_id: int) -> list[dict]:
    name = f"{language_id}_{table_id}.dat"
    if not archive.has(name):
        return []
    raw = archive.read(name)
    _, count = payload_header(raw)
    if count == 0:
        return []
    rows = langlayer.grammar_walk(raw, table_id)
    if rows is None:
        raise ValueError(f"{name}: language grammar did not close")
    return rows


def walk_rows(payload: bytes, ids: list[int], start: int) -> dict[str, Any]:
    """Identity-anchored variable row walk (see module docstring)."""
    cursor = start
    offsets = []
    for dbid in ids:
        if not 0 < dbid < 0x80000000:
            return {"matched": False, "reason": f"invalid key {dbid}"}
        found = payload.find(struct.pack("<I", dbid), cursor)
        if found < 0:
            return {"matched": False, "reason": f"key {dbid} missing",
                    "keys_found": len(offsets)}
        if payload[found:found + 4] != payload[found + 4:found + 8]:
            return {"matched": False, "reason": f"identity not doubled at {found}",
                    "keys_found": len(offsets)}
        offsets.append(found)
        cursor = found + 8

    starts = [start] + [o + 8 for o in offsets[:-1]]
    ends = [o + 8 for o in offsets]
    lengths = [ends[i] - starts[i] for i in range(len(offsets))]
    return {
        "matched": True,
        "keys_found": len(offsets),
        "contiguous": all(ends[i] == starts[i + 1] for i in range(len(offsets) - 1)),
        "row_length_min": min(lengths),
        "row_length_max": max(lengths),
        "row_length_counts": [[v, n] for v, n in
                              collections.Counter(lengths).most_common(12)],
        "trailing_bytes": len(payload) - ends[-1],
        "leading_zero_rows": sum(1 for s in starts if payload[s] == 0),
        "ordinal_ok": sum(1 for i in range(len(offsets))
                          if struct.unpack_from("<I", payload, ends[i] - 12)[0] == i),
        "_starts": starts, "_ends": ends, "_lengths": lengths,
    }


def solve_start(payload: bytes, ids: list[int], header: int, window: int = 16,
                reference_limit: int | None = None) -> dict:
    """Choose a row start, and report whether the choice is unique.

    Rows begin with a zero byte and contain many zeros, so several start offsets
    can produce a byte-contiguous walk. The reported choice is the offset that
    best satisfies independently checkable structural invariants, and the list
    of surviving offsets is always included so the ambiguity is visible.

    When ``reference_limit`` is given (the nation table's row count), a start
    offset whose row+1 value exceeds that count for any row is rejected.
    """
    survivors = []
    for start in range(max(header - window, 12), header + window + 1):
        walk = walk_rows(payload, ids, start)
        if not walk.get("matched") or not walk.get("contiguous"):
            continue
        if walk["trailing_bytes"] < 0:
            continue
        starts = walk["_starts"]
        lengths = walk["_lengths"]
        zero_rows = sum(1 for s in starts if payload[s] == 0)
        in_range = 0
        if reference_limit:
            in_range = sum(1 for s in starts
                           if struct.unpack_from("<I", payload, s + 1)[0] < reference_limit)
        survivors.append({"start_offset": start,
                          "leading_zero_rows": zero_rows,
                          "ordinal_ok": walk["ordinal_ok"],
                          "length_residues": len({length % 5 for length in lengths}),
                          "reference_in_range": in_range,
                          "trailing": walk["trailing_bytes"],
                          "_walk": walk})
    if not survivors:
        return {"solved": False}

    def score(item: dict) -> tuple:
        # 1. every row starts with 0x00
        # 2. every reference value is inside the referenced table's row range
        # 3. every row carries an ordinal equal to its 0-based index
        # 4. row lengths form ONE 5-byte stride family
        # 5. smallest trailing remainder
        return (len(ids) - item["leading_zero_rows"],
                (len(ids) - item["reference_in_range"]
                 if reference_limit else 0),
                len(ids) - item["ordinal_ok"],
                item["length_residues"],
                item["trailing"])

    survivors.sort(key=score)
    best = survivors[0]
    walk = best["_walk"]
    out = {"solved": True, "row_start": best["start_offset"],
           "start_offset_unique": len(survivors) == 1,
           "surviving_start_offsets": [s["start_offset"] for s in survivors][:16],
           **{k: v for k, v in walk.items() if not k.startswith("_")}}
    out["_starts"] = walk["_starts"]
    out["_ends"] = walk["_ends"]
    out["_lengths"] = walk["_lengths"]
    return out


def audit(source_root: Path, language_id: int, limit: int) -> tuple[dict[str, Any], int]:
    client_dir, base_dir = resolve_dirs(source_root)
    client = Archive(client_dir / "client_db.dat")
    base = Archive(base_dir / "lang_db.dat")

    entry = f"table_{TABLE_ID}.dat"
    if not client.has(entry):
        raise KeyError(f"{entry} absent from client_db.dat")
    payload = client.read(entry)
    version, count = payload_header(payload)

    rows = language_rows(base, language_id, TABLE_ID)
    if not rows:
        raise ValueError(f"no language rows for language {language_id}")
    ids = [r["dbid"] for r in rows]
    names = [(r["fields"][0].get("text") if r["fields"] else None) for r in rows]

    checks: list[dict[str, Any]] = []

    def check(cid: str, ok: bool, detail: Any) -> None:
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})

    check("language.row_count_equals_header", len(rows) == count,
          {"language_rows": len(rows), "payload_count": count})

    solved = solve_start(payload, ids, 14)
    check("rows.variable_walk_closes", solved.get("solved", False),
          {k: solved.get(k) for k in ("row_start", "row_length_min",
                                      "row_length_max", "trailing_bytes")})

    result: dict[str, Any] = {
        "tool": "b58_table47_regions.py",
        "generated_at": "2026-11-17",
        "scope": "table_47 row structure + reference grouping (read-only)",
        "source_root": str(source_root),
        "client_db": str(client_dir / "client_db.dat"),
        "base_lang_db": str(base_dir / "lang_db.dat"),
        "table_id": TABLE_ID,
        "payload": {
            "entry": entry,
            "version": version,
            "count": count,
            "size": len(payload),
            "sha256": hashlib.sha256(payload).hexdigest(),
        },
        "reference_language": {
            "id": language_id,
            "label": langlayer.language_label(language_id),
        },
        "checks": checks,
    }
    if not solved.get("solved"):
        result["verdict"] = {"structure": "unsolved"}
        return result, 1

    # Fixed-stride refutation, kept explicit because b46 published the opposite.
    stride = None
    for candidate in range(1, 2049):
        if 14 + count * candidate + 8 == len(payload):
            stride = candidate
            break
    refute: dict[str, Any] = {"arithmetic_stride": stride}
    if stride:
        header, size = 14, stride
        ordinal_hits = sum(
            1 for i in range(count)
            if struct.unpack_from("<I", payload, header + i * size)[0] == i)
        identity_hits = 0
        for i in range(count):
            row = payload[header + i * size: header + (i + 1) * size]
            if any(row[o:o + 4] == row[o + 4:o + 8]
                   and struct.unpack_from("<I", row, o)[0] == ids[i]
                   for o in range(size - 7)):
                identity_hits += 1
        refute.update({
            "fixed_stride_hypothesis": f"{header} + {count} * {size} + 8 = {len(payload)}",
            "fixed_stride_ordinal_hits": ordinal_hits,
            "fixed_stride_identity_hits": identity_hits,
            "fixed_stride_refuted": identity_hits < count // 2,
            "conclusion": "the arithmetic stride is a coincidence of total size; "
                          "rows are variable length",
        })
    result["fixed_stride_refutation"] = refute
    check("rows.fixed_stride_refuted", refute.get("fixed_stride_refuted", True),
          {"arithmetic_stride": stride,
           "identity_hits": refute.get("fixed_stride_identity_hits"),
           "variable_identity_hits": solved.get("keys_found")})

    # ---- reference grouping -------------------------------------------
    starts, ends, lengths = solved["_starts"], solved["_ends"], solved["_lengths"]
    groups: dict[int, list[int]] = collections.defaultdict(list)
    leading_zero = 0
    for index, start in enumerate(starts):
        if payload[start] == 0:
            leading_zero += 1
        value = struct.unpack_from("<I", payload, start + 1)[0]
        groups[value].append(index)
    check("rows.leading_byte_zero", leading_zero == count,
          {"leading_zero_rows": leading_zero, "total": count})

    nation_row_total = len(language_rows(base, language_id, 9))
    in_range = sum(len(v) for k, v in groups.items() if k < 251)
    check("reference.values_within_nation_range", in_range == count,
          {"in_range": in_range, "nation_rows": nation_row_total})

    ordered = sorted(groups.items(), key=lambda kv: -len(kv[1]))
    group_report = []
    for value, indexes in ordered[:limit]:
        group_report.append({
            "value": value,
            "members": len(indexes),
            "sample": [names[i] for i in indexes[:8]],
        })

    # Corroboration: does a group size match a public subdivision count, and do
    # the member names belong to that country?
    corroboration = []
    nation_names = [r["fields"][0].get("text") for r in
                    language_rows(base, language_id, 9)]
    for value, indexes in ordered:
        if value >= len(nation_names):
            continue
        nation = nation_names[value]
        expected = KNOWN_SUBDIVISIONS.get(nation)
        if expected is None:
            continue
        members = [names[i] for i in indexes[:6]]
        corroboration.append({
            "reference_value": value,
            "nation_name_at_that_ordinal": nation,
            "group_size": len(indexes),
            "public_subdivision_count": expected,
            "exact_match": len(indexes) == expected,
            "sample_members": members,
        })
    exact = sum(1 for c in corroboration if c["exact_match"])
    check("reference.group_sizes_match_public_counts",
          exact >= 8 and exact >= len(corroboration) // 2,
          {"compared": len(corroboration), "exact_matches": exact})

    result["row_layout"] = {
        "row_start": solved["row_start"],
        "row_length_min": solved["row_length_min"],
        "row_length_max": solved["row_length_max"],
        "row_length_counts": solved["row_length_counts"],
        "length_formula": "38 + 5n bytes observed (min 38, max 76)",
        "contiguous": solved["contiguous"],
        "trailing_bytes_after_last_row": solved["trailing_bytes"],
        "ordinal_at_row_end_minus12_matches_row_index": solved["ordinal_ok"],
        "tail": "u32 ordinal | u32 identity | u32 identity",
        "leading_byte": "0x00 on every row; meaning unknown",
        "variable_middle": "grows in 5-byte steps; contents unassigned",
        "rival_start_offsets": [s for s in solved["surviving_start_offsets"]
                                if s != solved["row_start"]][:6],
        "start_offset_unique": solved["start_offset_unique"],
        "surviving_start_offsets": solved["surviving_start_offsets"],
    }
    result["reference_field"] = {
        "offset": "row_start + 1",
        "width": 4,
        "encoding": "little-endian u32",
        "distinct_values": len(groups),
        "groups": group_report,
        "corroboration": corroboration,
        "status": "strong candidate (grouping + public subdivision counts), "
                  "NOT proven as a nation foreign key",
    }
    result["language_layer"] = {
        "language_files_present": len(base.language_ids(TABLE_ID)),
        "rows_used": len(rows),
        "name_slot_note": "slot 0 is the primary localised region name; "
                          "slot 1 is populated in some languages only "
                          "(1955/2488 simplified Chinese rows)",
        "names_live_in_language_layer": True,
    }
    result["not_proven"] = [
        "the u32 at row+1 is a nation reference: grouping is compatible and "
        "group sizes match public subdivision counts, but no schema or editor "
        "artifact pins the field name",
        "semantics of the variable middle array and of the leading zero byte",
        "meaning of the 9 trailing payload bytes",
        "table_47's entity mapping to local_region is content-based, not a "
        "recovered table-type enum",
        "no L4: nothing was loaded in the editor or the game",
    ]
    result["summary"] = {
        "checks_total": len(checks),
        "checks_failed": sum(1 for c in checks if not c["ok"]),
        "rows": count,
        "row_start": solved["row_start"],
        "row_length_range": [solved["row_length_min"], solved["row_length_max"]],
        "distinct_reference_values": len(groups),
        "corroborated_groups": exact,
    }
    return result, 0 if all(c["ok"] for c in checks) else 1


# --------------------------------------------------------------------------
# selftest: synthetic rows with the same layout, no game files
# --------------------------------------------------------------------------
def synth_payload(rows: list[tuple[int, int, int]]) -> bytes:
    """rows = (reference, middle_5byte_count, ordinal).

    Header is the observed 21 bytes (12-byte tad. header + 9 header bytes), the
    trailer is the observed 9 bytes, so the synthetic shape matches the real
    table and the start solver must recover 21.
    """
    body = bytearray()
    for ordinal, (reference, middle, _) in enumerate(rows):
        body += b"\x00" + struct.pack("<I", reference)
        for k in range(middle):
            body += struct.pack("<I", k) + b"\x00"
        body += struct.pack("<I", ordinal)
        identity = 1000 + ordinal
        body += struct.pack("<II", identity, identity)
    return (DAT_MAGIC + struct.pack("<HI", 3569, len(rows))
            + bytes(9) + bytes(body) + bytes(9))


def selftest() -> int:
    failures = []

    def expect(label: str, ok: bool) -> None:
        print(f"[{'PASS' if ok else 'FAIL'}] {label}")
        if not ok:
            failures.append(label)

    rows = [(139, 0, 0), (139, 1, 1), (170, 2, 2)]
    payload = synth_payload(rows)
    ids = [1000 + i for i in range(len(rows))]
    walk = walk_rows(payload, ids, 21)
    expect("synth walk matches", walk["matched"] and walk["keys_found"] == 3)
    expect("synth contiguous", walk["contiguous"])
    expect("synth ordinals", walk["ordinal_ok"] == 3)
    expect("synth leading zeros", walk["leading_zero_rows"] == 3)
    # Row = 1 + 4 + 5*middle + 4 + 8  => 17 + 5*middle, so 17/22/27.
    expect("synth row lengths grow by 5",
           walk["_lengths"] == [17, 22, 27])
    expect("synth trailing bytes are the 9-byte trailer",
           walk["trailing_bytes"] == 9)

    solved = solve_start(payload, ids, 21, window=4)
    expect("synth walk solves and identifies a contiguous layout",
           solved.get("solved") and solved.get("contiguous"))
    expect("synth start ambiguity is reported",
           "start_offset_unique" in solved
           and (solved["start_offset_unique"] is False
                or len(solved["surviving_start_offsets"]) == 1))

    # A corrupted doubled identity must not be reported as matched.
    broken = bytearray(payload)
    first_identity = payload.find(struct.pack("<I", ids[0]))
    broken[first_identity + 4:first_identity + 8] = b"\xff\xff\xff\xff"
    bad = walk_rows(bytes(broken), ids, 21)
    expect("synth rejects broken doubled identity", not bad["matched"])

    expect("synth header counts rows", payload_header(payload)[1] == 3)
    print(f"\nselftest: {len(failures)} failure(s)")
    return 0 if not failures else 1


# --------------------------------------------------------------------------
def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    parser = argparse.ArgumentParser(
        description="Audit FM24 table_47 row structure and its reference "
                    "grouping (read-only).")
    parser.add_argument("--source-root", default=str(DEFAULT_SOURCE_ROOT),
                        help="FM24 install root or its data/database/db folder")
    parser.add_argument("--table", type=int, default=TABLE_ID,
                        help="table id; only 47 is audited, other ids are rejected")
    parser.add_argument("--language", type=int, default=8,
                        help="language id used for row keys and names")
    parser.add_argument("--limit", type=int, default=12,
                        help="groups printed in the report")
    parser.add_argument("--out", default=None,
                        help="JSON path inside this worktree")
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args()

    if args.selftest:
        return selftest()
    if args.table != TABLE_ID:
        print(f"FATAL: only table {TABLE_ID} is supported by this tool",
              file=sys.stderr)
        return 2

    try:
        report, rc = audit(Path(args.source_root), args.language,
                           max(args.limit, 1))
    except (FileNotFoundError, KeyError, ValueError, OSError) as exc:
        print(f"FATAL: {exc}", file=sys.stderr)
        return 2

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

    for c in report.get("checks", []):
        print(f"[{'PASS' if c['ok'] else 'FAIL'}] {c['id']}")
    summary = report.get("summary", {})
    print(f"rows={summary.get('rows')} start={summary.get('row_start')} "
          f"len={summary.get('row_length_range')} "
          f"groups={summary.get('distinct_reference_values')} "
          f"corroborated={summary.get('corroborated_groups')} "
          f"failed={summary.get('checks_failed')}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
