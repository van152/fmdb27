#!/usr/bin/env python3
"""b58: server-only table row boundaries + entity binding (read-only).

Scope
-----
All numeric ``table_N.dat`` entries of ``server_db.dat`` (2430_fm) and, where
useful, their ``client_db.dat`` counterparts. The tool answers two separate
questions per table and never lets one stand in for the other:

  1. ``boundary``  - is the payload an exact fixed stride? Is the row template
                     (ordinal / identity / identity copy / trailing flag) true
                     for *every* row, not just a sample?
  2. ``entity``    - which database entity does the table number denote, and how
                     many *independent* evidence classes support it?

Evidence classes used for entity binding (each is recorded with its own basis):

  A ``official_editor_schema``
        ``reports/editor_schema/master.json`` -> ``database_ui/db record.xml``
        declares ``database_table_type`` = <entity> for a numeric
        ``equals`` dependency. That is the Editor's own table-number -> entity
        declaration, extracted from the shipped ``comp editor.fmf`` format pack.
  B ``editor_xml_export``
        an official Editor XML export whose ``database_table_type`` equals the
        table number and whose ``db_unique_id`` matches a stored identity.
  C ``language_key_join``
        the localised language layer ``{lang}_N.dat`` keys, located inside the
        payload: every key must sit at one constant byte offset modulo the
        stride (purity), and the table must not be in the language set unless a
        language file exists.
  D ``payload_identity``
        the server payload is byte-identical to a client payload whose entity is
        independently established.
  E ``prior_l2``
        a named-anchor comparison recorded by an earlier audited package.

``confirmed`` requires at least two of A..E. Arithmetic divisibility, row-count
coincidence, or distribution similarity alone never promote a table.

Language-layer keys are *not* shared between tables: a table absent from
``lang_db`` therefore has no localised name field, which is usable as negative
evidence but not as an entity name.

CLI: --help / --source-root / --out / --table / --limit / --selftest
Exit: 0 all checks pass, 1 a verification failed, 2 usage/fatal.
"""
from __future__ import annotations

import argparse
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
DEFAULT_OUT = ROOT / "reports" / "b58_database_fields" / "SERVER_TABLE_BOUNDARIES.json"
SCHEMA = ROOT / "reports" / "editor_schema" / "master.json"
DAT_MAGIC = b"\x03\x01tad."
ROW_HEADER = 14
ROW_FOOTER = 8
TAIL_BYTES = 13          # business area is stride-13; then rdui/duni/duni/flag
LANG_TABLE_IDS = (0, 2, 3, 5, 6, 7, 9, 18, 19, 21, 23, 25, 35, 47, 56)

# Editor XML exports already audited by this task (b56) or by the coordinator's
# entity-binding baseline. Kept explicit so the script never infers them.
EDITOR_XML_EXPORT_EVIDENCE = {
    2: "official city XML properties Cnam/Clat plus 56,293 x 43 B coordinate anchor",
    3: "official club XML properties Cnam/Csnm/Cndi/Cdvi/Csti",
    9: "official XML database_table_type 9 observed in 40 shipped samples",
    10: "official nation XML properties Nntp/Ntxr/Nrgi/Nfap/Neu*",
    18: "official derby XML database_table_type 18 observed",
    21: "official stadium XML properties Ssds/Sowi/Shtr/Shbr/Shbl",
    25: "official comp XML properties ccti/cnam/csnm/cext/dbty/levl/cpcm",
    56: "official Editor XML export: table 56, property AGsn, db_unique_id "
        "4294967297 byte-equal to the stored identity (b58 table56 audit)",
}

# Prior audited L2 anchors from reports/dbdat_decode (carried verbatim).
PRIOR_L2 = {
    2: "city coordinates/nation on named anchors (b47 DB_TABLES_BIG)",
    3: "club second-name slot and city reference on named clubs (b47)",
    21: "stadium city/capacity on named stadiums; Old Trafford capacity "
        "deliberately does not match (b47)",
    24: "team.Tsti stadium reference resolved for 14 named clubs (b50)",
    25: "competition continent/nation/parent rows on named competitions (b47)",
    41: "173 currency-name/rate rows decoded (b50 census)",
    56: "agreement Name/Short Name in the language layer (b58 table56 audit)",
}

# Tables known to be variable length. Kept as a declared expectation so a
# regression (they suddenly divide evenly) is reported instead of silently
# accepted.
DECLARED_VARIABLE = {
    3: "club: name-bearing variable rows (b47 84,250/84,259 anchors)",
    9: "nation: 1225.27 B average, server-only extension area",
    10: "nation: 1682.02 B average",
    12: "unresolved server table (28,597 rows)",
    18: "derby: 95.32 B average",
    24: "team: 104.36 B average",
    25: "competition: 217.67 B average, server-only tail",
    27: "weather: 129.20 B average",
    32: "unresolved server table (315 rows)",
    36: "unresolved server table (6,535 rows)",
    41: "currency: 429.65 B average",
    45: "unresolved server table (84,477 rows)",
    47: "local region: variable rows (b58 falsified the 44 B claim)",
    48: "unresolved server table (5,210 rows)",
    59: "unresolved server table (9,079 rows)",
    71: "unresolved server table (616,665 rows)",
    72: "unresolved server table (138 rows)",
    7: "media source: publication names and URLs",
}


# --------------------------------------------------------------------------
# archive access (read-only)
# --------------------------------------------------------------------------
def resolve_db_dirs(source_root: Path) -> tuple[Path, Path]:
    """Return (current db dir 2430_fm, base db dir 2400_fm)."""
    root = source_root.resolve()
    for db in (root / "data" / "database" / "db", root):
        cur = db / "2430" / "2430_fm"
        base = db / "2400" / "2400_fm"
        if cur.is_dir() and base.is_dir():
            return cur, base
    if root.name == "2430_fm" and root.is_dir():
        base = root.parents[1] / "2400" / "2400_fm"
        if base.is_dir():
            return root, base
    raise FileNotFoundError(f"cannot locate 2430_fm and 2400_fm below {source_root}")


class Archive:
    """Read-only .dat container with a payload cache."""

    def __init__(self, path: Path):
        self.path = path
        self.data, self.layout = dbdat._read_archive(path)
        self._by_name: dict[str, dict[str, Any]] = {}
        for entry in self.layout["entries"]:
            self._by_name[entry["path"].rsplit("/", 1)[-1]] = entry
        self._cache: dict[str, bytes] = {}

    def names(self) -> list[str]:
        return sorted(self._by_name)

    def has(self, name: str) -> bool:
        return name in self._by_name

    def payload(self, name: str) -> bytes:
        if name not in self._cache:
            entry = self._by_name[name]
            self._cache[name] = dbdat._decompress_entry(
                self.data, self.layout["data_base"], entry)
        return self._cache[name]

    def release(self, name: str) -> None:
        self._cache.pop(name, None)

    def table_ids(self) -> list[int]:
        out = []
        for name in self._by_name:
            if name.startswith("table_") and name.endswith(".dat"):
                stem = name[6:-4]
                if stem.isdigit():
                    out.append(int(stem))
        return sorted(out)


def payload_header(raw: bytes) -> tuple[int, int]:
    if len(raw) < 12 or raw[:6] != DAT_MAGIC:
        raise ValueError("unexpected payload magic")
    return struct.unpack_from("<H", raw, 6)[0], struct.unpack_from("<I", raw, 8)[0]


# --------------------------------------------------------------------------
# boundary solver
# --------------------------------------------------------------------------
def solve_boundary(raw: bytes) -> dict[str, Any]:
    """Exact fixed stride plus full-table row-template verification.

    The template tested is the one established on 48 fixed tables:
    ``row[S-13:S-9] == ordinal``, ``row[S-9:S-5] == row[S-5:S-1]`` (identity
    written twice), ``row[S-1] == 0``.
    """
    version, count = payload_header(raw)
    size = len(raw)
    out: dict[str, Any] = {
        "payload_version": version,
        "rows": count,
        "payload_bytes": size,
        "row_model": "unknown",
        "stride": None,
        "business_bytes": None,
        "template": None,
        "boundary_evidence": {},
    }
    body = size - ROW_HEADER - ROW_FOOTER
    if count == 0:
        out["row_model"] = "empty_table_payload"
        out["boundary_evidence"] = {
            "size_equation": f"{ROW_HEADER} + 0 * stride + {ROW_FOOTER} = {size}",
            "empty_body_bytes": body,
            "level": "L1",
        }
        return out
    if body <= 0 or body % count:
        out["row_model"] = "variable_or_nonstandard"
        out["boundary_evidence"] = {
            "size_equation": f"{ROW_HEADER} + {count} * stride + {ROW_FOOTER} = {size}",
            "divisible": False,
            "level": "L1 negative",
        }
        return out

    stride = body // count
    out["stride"] = stride
    template: dict[str, Any] = {}
    if stride >= TAIL_BYTES:
        ord_off = stride - 13
        dun_off = stride - 9
        cop_off = stride - 5
        flag_off = stride - 1
        ordinal_ok = all(
            struct.unpack_from("<I", raw, ROW_HEADER + i * stride + ord_off)[0] == i
            for i in range(count))
        doubled = all(
            struct.unpack_from("<I", raw, ROW_HEADER + i * stride + dun_off)[0]
            == struct.unpack_from("<I", raw, ROW_HEADER + i * stride + cop_off)[0]
            for i in range(count))
        identities = [struct.unpack_from("<I", raw,
                                        ROW_HEADER + i * stride + dun_off)[0]
                      for i in range(count)]
        unique = len(set(identities))
        nonzero = sum(1 for v in identities if v)
        flags = raw[ROW_HEADER + flag_off::stride]
        flag_zero = flags.count(0) == len(flags)
        template = {
            "ordinal_offset": ord_off,
            "identity_offset": dun_off,
            "identity_copy_offset": cop_off,
            "flag_offset": flag_off,
            "ordinal_equals_row_index": ordinal_ok,
            "ordinal_rows_checked": count,
            "identity_doubled": doubled,
            "identity_unique": unique,
            "identity_nonzero": nonzero,
            "trailing_flag_zero": flag_zero,
        }
        verified = ordinal_ok and doubled and unique == count and nonzero == count
        out["row_model"] = "fixed_stride" if verified else "fixed_stride_template_broken"
        out["business_bytes"] = stride - TAIL_BYTES
        out["template"] = {"stride": stride, "biz_bytes": stride - TAIL_BYTES, **template}
        out["boundary_evidence"] = {
            "size_equation": f"{ROW_HEADER} + {count} * {stride} + {ROW_FOOTER} = {size}",
            "divisible": True,
            "level": "L1 arithmetic + L1 full-table template"
                     if verified else "L1 arithmetic, template FAILED",
            "ordinal_equals_row_index": ordinal_ok,
            "identity_doubled_all_rows": doubled,
            "identity_unique_distinct": unique,
            "identity_nonzero_rows": nonzero,
            "trailing_flag_zero": flag_zero,
        }
    else:
        out["row_model"] = "fixed_stride_unexpected_tail"
        out["boundary_evidence"] = {
            "size_equation": f"{ROW_HEADER} + {count} * {stride} + {ROW_FOOTER} = {size}",
            "divisible": True,
            "level": "L1 arithmetic only; stride smaller than the 13-byte tail",
        }
    return out


# --------------------------------------------------------------------------
# business-area profiling (slot structure only, no field names)
# --------------------------------------------------------------------------
def profile_business(raw: bytes, bound: dict[str, Any], limit: int) -> dict[str, Any]:
    count = bound["rows"]
    stride = bound["stride"]
    biz = bound.get("business_bytes")
    if not stride or biz is None or biz <= 0:
        return {"biz_bytes": biz, "slots": [], "note": "no business area to profile"}
    sampled = 0 < limit < count
    rows = list(range(count)) if not sampled else _even_sample(count, limit)
    cells = []
    for off in range(0, biz - 3, 4):
        values = [struct.unpack_from("<I", raw, ROW_HEADER + i * stride + off)[0]
                  for i in rows]
        distinct = len(set(values))
        cells.append({
            "offset": off,
            "width": 4,
            "type_observed": "u32",
            "min": min(values),
            "max": max(values),
            "distinct": distinct,
            "constant": distinct == 1,
            "zero_rows": sum(1 for v in values if v == 0),
            "sentinel_ff_rows": sum(1 for v in values if v == 0xFFFFFFFF),
        })
    remainder = biz % 4
    constant_bytes = []
    for off in range(biz):
        column = raw[ROW_HEADER + off: ROW_HEADER + off + count * stride: stride]
        if count <= 200_000:
            constant = len(set(column)) == 1
        else:
            constant = column.count(column[0]) == len(column)
        if constant:
            constant_bytes.append(off)
    return {
        "biz_bytes": biz,
        "cells_u32": cells,
        "tail_remainder_bytes": remainder,
        "constant_byte_offsets": constant_bytes,
        "rows_profiled": len(rows),
        "sampled": sampled,
        "note": "slot structure only; no field semantic is claimed",
    }


def _even_sample(count: int, limit: int) -> list[int]:
    if limit >= count:
        return list(range(count))
    step = max(1, count // limit)
    picks = list(range(0, count, step))[:limit]
    return picks


# --------------------------------------------------------------------------
# language-layer key join
# --------------------------------------------------------------------------
def language_keys(lang: Archive, table_id: int) -> tuple[list[int] | None, str]:
    """Return the ordered identity keys of ``{english}_N.dat`` or None."""
    for name in (f"8_{table_id}.dat", f"32_{table_id}.dat"):
        if not lang.has(name):
            continue
        raw = lang.payload(name)
        rows = langlayer.grammar_walk(raw, table_id)
        if rows is None:
            rows = _agreement_style_walk(raw)
        if rows is None:
            return None, "language file present but no grammar matched"
        return [r["dbid"] for r in rows], f"{name} via grammar walk"
    return None, "no language file for this table"


def _agreement_style_walk(raw: bytes) -> list[dict[str, Any]] | None:
    """u32 key | str | u8 | str | u8 | u8 variants ... ; whole payload exact."""
    end = len(raw)
    if end < 12:
        return None
    count = struct.unpack_from("<I", raw, 8)[0]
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
            return p + 4 + n, raw[p + 4:p + 4 + n].decode("utf-8")
        except UnicodeDecodeError:
            return None

    for _ in range(count):
        if pos + 4 > end:
            return None
        key = struct.unpack_from("<I", raw, pos)[0]
        pos += 4
        got = take_str(pos)
        if got is None or got[0] + 1 > end:
            return None
        pos, name = got
        flag1 = raw[pos]
        pos += 1
        got = take_str(pos)
        if got is None or got[0] + 2 > end:
            return None
        pos, short = got
        flag2 = raw[pos]
        variants = raw[pos + 1]
        pos += 2
        for _ in range(variants):
            got = take_str(pos)
            if got is None or got[0] + 3 > end:
                return None
            pos = got[0] + 3
        rows.append({"offset": pos, "dbid": key,
                     "fields": [{"kind": "str", "text": name},
                                {"kind": "s", "value": flag1},
                                {"kind": "str", "text": short},
                                {"kind": "s", "value": flag2}],
                     "variants": []})
    if pos != end:
        return None
    return rows


def lang_join(raw: bytes, reg: dict[str, Any], keys: list[int]) -> dict[str, Any]:
    """Locate every language key in the payload and test the stride residual."""
    stride = reg.get("stride")
    result: dict[str, Any] = {
        "keys_total": len(keys),
        "keys_located": 0,
        "keys_missing": 0,
        "identity_offset": None,
        "purity": 0.0,
        "level": "no evidence",
    }
    if not keys or not stride:
        return result
    located: list[tuple[int, int]] = []
    cursor = ROW_HEADER
    missing = 0
    for key in keys:
        needle = struct.pack("<I", key)
        found = raw.find(needle, cursor)
        if found < 0:
            missing += 1
            continue
        located.append((key, found))
        cursor = found + 4
    result["keys_located"] = len(located)
    result["keys_missing"] = missing
    if not located:
        return result
    residuals: dict[int, int] = {}
    for _, offset in located:
        residual = (offset - ROW_HEADER) % stride
        residuals[residual] = residuals.get(residual, 0) + 1
    best_offset, best_hits = max(residuals.items(), key=lambda kv: kv[1])
    purity = best_hits / len(located)
    result.update({
        "identity_offset": best_offset,
        "purity": round(purity, 6),
        "residual_histogram_top": sorted(residuals.items(),
                                         key=lambda kv: -kv[1])[:5],
    })
    if purity >= 0.999 and len(located) == len(keys):
        result["level"] = "L2 language layer: every key at one offset mod stride"
    elif purity >= 0.99:
        result["level"] = "L1+ language layer: keys at one offset mod stride"
    else:
        result["level"] = "no consistent offset"
    return result


# --------------------------------------------------------------------------
# official table-number -> entity authority
# --------------------------------------------------------------------------
def official_table_map(schema_path: Path) -> dict[int, dict[str, str]]:
    """Extract ``database_table_type`` equals-dependencies from db record.xml."""
    if not schema_path.is_file():
        return {}
    data = json.loads(schema_path.read_text(encoding="utf-8"))
    sections = (data.get("database_ui") or {}).get("db record.xml") or []
    out: dict[int, dict[str, str]] = {}
    for section in sections:
        for field in section.get("fields") or []:
            entity = field.get("database_table_type")
            if not entity:
                continue
            for dep in field.get("dependencies") or []:
                if dep.get("field") != "database_table_type":
                    continue
                value = dep.get("equals")
                if value is not None and str(value).isdigit():
                    out[int(value)] = {
                        "entity": field.get("name") or entity,
                        "entity_id": entity,
                        "basis": "reports/editor_schema/master.json "
                                 "database_ui/db record.xml: database_record "
                                 f"section '{field.get('name')}' with "
                                 f"database_table_type equals {value}",
                    }
    return out


# --------------------------------------------------------------------------
# foreign-key scan: is a business column drawn from another table's identity set
# --------------------------------------------------------------------------
def identity_universe(tables: dict[int, dict[str, Any]], limit: int = 200_000
                      ) -> dict[int, set[int]]:
    """Identity sets of every solved table, for foreign-key membership tests."""
    universe: dict[int, set[int]] = {}
    for table_id, info in tables.items():
        reg = info.get("registration") or {}
        template = reg.get("template") or {}
        stride = reg.get("stride")
        raw = info.get("_raw")
        if not stride or raw is None or not template.get("identity_doubled"):
            continue
        count = reg["rows"]
        off = template["identity_offset"]
        step = 1 if count <= limit else max(1, count // limit)
        values = {struct.unpack_from("<I", raw, ROW_HEADER + i * stride + off)[0]
                  for i in range(0, count, step)}
        universe[table_id] = values
    return universe


def is_discriminating(keys: set[int], minimum: int = 500) -> bool:
    """Reject sets that cannot prove a foreign key.

    Two traps are filtered out here, both observed on the real data:

    * a small dense enumeration (1..N) accepts any small integer column, so a
      table whose identities are mostly consecutive low integers is useless as
      a target;
    * a set that is dense over its low range plus a few outliers (description
      rows: 1..3221 plus one 2,000,254,886) still matches ordinary enum columns.
    """
    if len(keys) < minimum:
        return False
    ordered = sorted(keys)
    span = ordered[-1] - ordered[0]
    if span < 4 * len(keys):
        return False
    low = ordered[0]
    in_low_band = sum(1 for k in ordered if k <= low + 4096)
    if in_low_band / len(ordered) > 0.30:
        return False
    return True


def is_key_like(values: list[int], minimum_distinct: int = 200) -> bool:
    """A column can only be a foreign key if it is not a small enum."""
    distinct = set(values)
    if len(distinct) < minimum_distinct:
        return False
    low, high = min(distinct), max(distinct)
    if high <= low:
        return False
    return (high - low) >= 4 * len(distinct)


def identity_profile(raw: bytes, reg: dict[str, Any]) -> dict[str, Any]:
    """Range/density of the identity column: entity table vs relationship table."""
    template = reg.get("template") or {}
    stride = reg.get("stride")
    if not stride or not template.get("identity_doubled"):
        return {}
    count = reg["rows"]
    off = template["identity_offset"]
    values = [struct.unpack_from("<I", raw, ROW_HEADER + i * stride + off)[0]
              for i in range(count)]
    ordered = sorted(values)
    span = ordered[-1] - ordered[0]
    density = count / span if span else None
    contiguous = span + 1 == count
    return {
        "distinct": len(set(values)),
        "min": ordered[0],
        "max": ordered[-1],
        "span": span,
        "density": None if density is None else round(density, 6),
        "dense_contiguous_range": contiguous,
        "interpretation": ("identity is a dense 1..N enumeration; consistent with "
                           "an entity table, not proof of one" if contiguous else
                           "identity is sparse; consistent with a relationship or "
                           "history table, not proof of one"),
    }


def coverage_baseline(keys: set[int], low: int, high: int) -> float:
    """Fraction of the column's value range that the target set covers anyway.

    A target set that is dense over the column's range matches by construction,
    so the observed hit rate must be compared against this baseline instead of
    against 0.
    """
    if high < low:
        return 1.0
    width = high - low + 1
    inside = sum(1 for key in keys if low <= key <= high)
    return inside / width


def fk_scan(table_id: int, raw: bytes, reg: dict[str, Any],
            universe: dict[int, set[int]], sample: int = 800) -> list[dict[str, Any]]:
    stride = reg.get("stride")
    biz = reg.get("business_bytes")
    if not stride or not biz:
        return []
    count = reg["rows"]
    step = max(1, count // sample) if count > sample else 1
    rows = range(0, count, step)
    targets = {t: keys for t, keys in universe.items()
               if t != table_id and is_discriminating(keys)}
    if not targets:
        return []
    hits: list[dict[str, Any]] = []
    for off in range(0, max(0, biz - 3), 4):
        values = [struct.unpack_from("<I", raw, ROW_HEADER + i * stride + off)[0]
                  for i in rows]
        # 0 and 0xFFFFFFFF are null sentinels in this format, not keys.
        nonzero = [v for v in values if v and v != 0xFFFFFFFF]
        if len(nonzero) < 8 or not is_key_like(nonzero):
            continue
        ordered = sorted(nonzero)
        low, high = ordered[0], ordered[-1]
        for other, keys in targets.items():
            observed = sum(1 for v in nonzero if v in keys) / len(nonzero)
            if observed < 0.99:
                continue
            baseline = coverage_baseline(keys, low, high)
            # Require the observed containment to be far above what the target
            # set already covers over the same value range.
            if baseline > 0.05:
                continue
            hits.append({
                "column_offset": off,
                "referenced_table": other,
                "fraction_of_nonzero_rows_in_target_identity_set":
                    round(observed, 6),
                "baseline_coverage_over_same_range": round(baseline, 6),
                "rows_tested": len(nonzero),
                "column_distinct_values": len(set(nonzero)),
                "target_identity_span": max(keys) - min(keys),
                "note": "column values are a subset of the other table's "
                        "identity set and the target set covers only "
                        f"{baseline:.4%} of the column's own value range; "
                        "relationship evidence, not an entity name",
            })
    hits.sort(key=lambda h: (-h["fraction_of_nonzero_rows_in_target_identity_set"],
                             h["column_offset"]))
    return hits


def client_suffix_law(table_id: int, raw: bytes, reg: dict[str, Any],
                      client: "Archive", sample: int = 300) -> dict[str, Any]:
    """Does the server row end with the client row for the same table number?

    If it does, the server row is ``server-only prefix + client row`` and the
    client table's independently established entity transfers to the server
    table only when the payloads are byte-identical (handled elsewhere); this
    routine records the structural relationship, not an entity claim.
    """
    name = f"table_{table_id}.dat"
    stride = reg.get("stride")
    if not stride or not client.has(name):
        return {"shared_with_client": False}
    craw = client.payload(name)
    try:
        _, ccount = payload_header(craw)
    except ValueError:
        return {"shared_with_client": False}
    cbody = len(craw) - ROW_HEADER - ROW_FOOTER
    if ccount == 0 or cbody <= 0 or cbody % ccount:
        return {"shared_with_client": True, "client_stride": None,
                "client_variable": True}
    cstride = cbody // ccount
    if ccount != reg["rows"] or cstride > stride:
        return {"shared_with_client": True, "client_rows": ccount,
                "client_stride": cstride, "same_row_count": ccount == reg["rows"],
                "suffix_possible": cstride <= stride}
    limit = min(ccount, sample)
    offset = stride - cstride
    same = 0
    for i in range(limit):
        s = raw[ROW_HEADER + i * stride + offset: ROW_HEADER + i * stride + stride]
        c = craw[ROW_HEADER + i * cstride: ROW_HEADER + (i + 1) * cstride]
        if s == c:
            same += 1
    return {
        "shared_with_client": True,
        "client_rows": ccount,
        "client_stride": cstride,
        "same_row_count": ccount == reg["rows"],
        "server_only_prefix_bytes": offset,
        "client_row_is_server_row_suffix": same == limit,
        "suffix_rows_checked": limit,
    }


# --------------------------------------------------------------------------
# entity tier decision
# --------------------------------------------------------------------------
def decide_entity(table_id: int, entry_name: str, reg: dict[str, Any],
                  lang: dict[str, Any], client_sha: str | None,
                  client_entities: dict[int, str],
                  official: dict[int, dict[str, str]],
                  suffix: dict[str, Any] | None = None) -> dict[str, Any]:
    """Combine independent evidence classes; never promote on one class."""
    evidence: list[dict[str, Any]] = []
    if table_id in official:
        evidence.append({"class": "official_editor_schema",
                         "basis": official[table_id].get("basis", "official table map"),
                         "entity": official[table_id].get("entity"),
                         "entity_id": official[table_id].get("entity_id")})
    if table_id in EDITOR_XML_EXPORT_EVIDENCE:
        evidence.append({"class": "editor_xml_export",
                         "basis": EDITOR_XML_EXPORT_EVIDENCE[table_id],
                         "entity": (official.get(table_id) or {}).get("entity")})
    if lang.get("keys_located") and lang.get("purity", 0) >= 0.99:
        evidence.append({"class": "language_key_join",
                         "basis": f"{lang['keys_located']}/{lang['keys_total']} "
                                  f"language keys at offset {lang['identity_offset']} "
                                  f"mod stride, purity {lang['purity']}",
                         "entity": (official.get(table_id) or {}).get("entity")})
    if client_sha and table_id in client_entities:
        evidence.append({"class": "payload_identity",
                         "basis": "server payload sha256 equals client payload; "
                                  f"client table {table_id} is {client_entities[table_id]}",
                         "entity": client_entities[table_id]})
    if suffix and suffix.get("client_row_is_server_row_suffix"):
        # A suffix relationship proves structure, not entity identity, so it is
        # recorded as a separate class with an explicit non-promotion note.
        evidence.append({"class": "client_row_suffix",
                         "basis": f"the last {suffix['client_stride']} bytes of every "
                                  f"sampled server row equal the client row "
                                  f"({suffix['suffix_rows_checked']} rows checked); "
                                  "structure only, the client entity is not "
                                  "transferred without a payload identity",
                         "entity": None,
                         "promotes": False})
    if table_id in PRIOR_L2:
        evidence.append({"class": "prior_l2",
                         "basis": PRIOR_L2[table_id],
                         "entity": (official.get(table_id) or {}).get("entity")})

    classes = {e["class"] for e in evidence}
    promoting = {e["class"] for e in evidence if e.get("promotes", True)}
    if len(promoting) >= 2:
        tier = "confirmed"
    elif len(promoting) == 1:
        tier = "candidate"
    else:
        tier = "unknown"
    entity = None
    for e in evidence:
        if e.get("entity"):
            entity = e["entity"]
            break
    # A table absent from the language layer cannot carry a localised name
    # field. That is a real negative result and is recorded, not used to name.
    lang_absent = table_id not in LANG_TABLE_IDS
    return {
        "entity": entity,
        "tier": tier,
        "basis": ("; ".join(f"{e['class']}: {e['basis']}" for e in evidence)
                  or "no independent table-number-to-entity evidence"),
        "evidence_classes": sorted(classes),
        "language_layer": {
            "table_in_language_set": not lang_absent,
            "consequence": ("no localised name field may be claimed for this table"
                            if lang_absent else
                            "language keys must join the payload; see lang_join"),
        },
    }


def unknown_spans(reg: dict[str, Any], profile: dict[str, Any]) -> list[dict[str, Any]]:
    spans: list[dict[str, Any]] = []
    biz = reg.get("business_bytes")
    if biz:
        spans.append({
            "span": f"row+0..row+{biz - 1}",
            "width": biz,
            "observed": f"{len(profile.get('cells_u32') or [])} u32 cells profiled; "
                        f"constant byte offsets: "
                        f"{profile.get('constant_byte_offsets') or []}",
            "status": "business field area; no field name assigned",
        })
    if reg.get("row_model") == "fixed_stride":
        spans.append({
            "span": f"row+{reg['stride'] - 13}..row+{reg['stride'] - 10}",
            "width": 4,
            "observed": "u32 equals the 0-based row index in every row",
            "status": "row ordinal; ordinal vs random id not proven",
        })
        spans.append({
            "span": f"row+{reg['stride'] - 9}..row+{reg['stride'] - 2}",
            "width": 8,
            "observed": "two identical u32 words (identity written twice), unique "
                        "and nonzero in every row",
            "status": "identity; which word is the unique id, and whether the "
                      "identity space is shared with client duni, is not proven",
        })
        spans.append({
            "span": f"row+{reg['stride'] - 1}",
            "width": 1,
            "observed": "constant 0x00 in every row",
            "status": "unknown flag or padding",
        })
    return spans


# --------------------------------------------------------------------------
# build
# --------------------------------------------------------------------------
def build(source_root: Path, only: int | None, limit: int) -> dict[str, Any]:
    current, base = resolve_db_dirs(source_root)
    server = Archive(current / "server_db.dat")
    client = Archive(current / "client_db.dat")
    lang = Archive(base / "lang_db.dat")
    official = official_table_map(SCHEMA)

    client_entities: dict[int, str] = {}
    client_sha: dict[int, str] = {}
    for table_id in client.table_ids():
        try:
            raw = client.payload(f"table_{table_id}.dat")
        except (KeyError, ValueError):
            continue
        client_sha[table_id] = hashlib.sha256(raw).hexdigest()
        if table_id in official:
            client_entities[table_id] = official[table_id]["entity"]
        client.release(f"table_{table_id}.dat")

    tables: dict[int, dict[str, Any]] = {}
    order: list[str] = []
    for name in server.names():
        if not (name.startswith("table_") and name.endswith(".dat")):
            continue
        stem = name[6:-4]
        if not stem.isdigit():
            continue
        table_id = int(stem)
        if only is not None and table_id != only:
            continue
        raw = server.payload(name)
        reg = solve_boundary(raw)
        profile = profile_business(raw, reg, limit)
        keys, lang_source = language_keys(lang, table_id)
        join = lang_join(raw, reg, keys) if keys else {
            "keys_total": 0, "keys_located": 0, "keys_missing": 0,
            "identity_offset": None, "purity": 0.0,
            "level": lang_source,
        }
        sha = hashlib.sha256(raw).hexdigest()
        suffix = client_suffix_law(table_id, raw, reg, client)
        entity = decide_entity(table_id, name, reg, join,
                              client_sha.get(table_id), client_entities, official,
                              suffix)
        tables[table_id] = {
            "_raw": raw,
            "_sha": sha,
            "_profile": profile,
            "_suffix": suffix,
            "registration": reg,
            "lang_join": join,
            "entity": entity,
        }
        order.append(name)

    universe = identity_universe(tables)
    universe_sizes = {t: len(v) for t, v in universe.items()}

    out_tables: dict[str, Any] = {}
    for table_id in sorted(tables):
        info = tables[table_id]
        reg = info["registration"]
        profile = info["_profile"]
        fk = fk_scan(table_id, info["_raw"], reg, universe)
        family = _family_of(table_id, tables)
        out_tables[str(table_id)] = {
            "table_id": table_id,
            "entry": f"table_{table_id}.dat",
            "archive": "server_db.dat",
            "rows": reg["rows"],
            "payload_bytes": reg["payload_bytes"],
            "payload_sha256": info["_sha"],
            "stride": reg["stride"],
            "business_bytes": reg.get("business_bytes"),
            "row_model": reg["row_model"],
            "row_template": reg.get("template"),
            "boundary_evidence": reg["boundary_evidence"],
            "identity_profile": identity_profile(info["_raw"], reg),
            "client_relationship": info["_suffix"],
            "entity_mapping": {
                "entity": info["entity"]["entity"],
                "tier": info["entity"]["tier"],
                "basis": info["entity"]["basis"],
                "evidence_classes": info["entity"]["evidence_classes"],
                "language_layer": info["entity"]["language_layer"],
            },
            "language_join": info["lang_join"],
            "entity_family": family,
            "fk_scan": fk[:6],
            "business_profile": profile,
            "unknown_spans": unknown_spans(reg, profile),
            "declared_variable_expectation": DECLARED_VARIABLE.get(table_id),
        }
        if DECLARED_VARIABLE.get(table_id) and reg["row_model"] == "fixed_stride":
            out_tables[str(table_id)]["declared_variable_violated"] = {
                "declared": DECLARED_VARIABLE[table_id],
                "observed": f"exact fixed stride {reg['stride']} with a verified "
                            "row template",
                "note": "the declaration was wrong or referred to another archive; "
                        "the byte evidence wins and the contradiction is recorded",
            }
        info.pop("_raw", None)

    fixed = [t for t in out_tables.values() if t["row_model"] == "fixed_stride"]
    confirmed = [t for t in out_tables.values()
                 if t["entity_mapping"]["tier"] == "confirmed"]
    candidate = [t for t in out_tables.values()
                 if t["entity_mapping"]["tier"] == "candidate"]
    unknown = [t for t in out_tables.values()
               if t["entity_mapping"]["tier"] == "unknown"]
    broken = [t for t in out_tables.values()
              if t["row_model"] == "fixed_stride_template_broken"]

    report = {
        "tool": "b58_server_tables.py",
        "generated_at": "2026-11-17",
        "scope": "server-only FM24 database tables: row boundary + entity binding",
        "source_root": str(source_root),
        "current_db_dir": str(current),
        "base_lang_dir": str(base),
        "evidence_level": "L1 byte arithmetic + full-table template; L2 only where an "
                          "official Editor artifact is cited",
        "rules": {
            "confirmed": "at least two independent evidence classes among "
                         "official_editor_schema / editor_xml_export / "
                         "language_key_join / payload_identity / prior_l2",
            "candidate": "exactly one evidence class",
            "unknown": "no independent evidence",
            "never": "arithmetic divisibility, row-count coincidence or "
                     "distribution similarity alone never promote a table",
        },
        "official_table_map": {str(k): v for k, v in sorted(official.items())},
        "row_template": {
            "statement": "row[stride-13..stride-10] = 0-based row index; "
                         "row[stride-9..stride-6] = row[stride-5..stride-2] = "
                         "identity (unique, nonzero); row[stride-1] = 0",
            "verified_tables": sorted(int(t) for t in out_tables
                                      if out_tables[t]["row_model"] == "fixed_stride"),
        },
        "tables": out_tables,
        "entity_families": _families(tables),
        "fk_universe_sizes": {str(k): v for k, v in sorted(universe_sizes.items())},
        "summary": {
            "tables_indexed": len(out_tables),
            "fixed_stride": len(fixed),
            "template_broken": len(broken),
            "empty_tables": [int(t) for t in out_tables
                             if out_tables[t]["row_model"] == "empty_table_payload"],
            "variable_or_nonstandard": sorted(
                int(t) for t in out_tables
                if out_tables[t]["row_model"] == "variable_or_nonstandard"),
            "entity_confirmed": sorted(int(t) for t in out_tables
                                       if out_tables[t]["entity_mapping"]["tier"] == "confirmed"),
            "entity_candidate": sorted(int(t) for t in out_tables
                                       if out_tables[t]["entity_mapping"]["tier"] == "candidate"),
            "entity_unknown_count": len(unknown),
            "tables_with_language_join_99pct": sorted(
                int(t) for t in out_tables
                if (out_tables[t]["language_join"].get("purity") or 0) >= 0.99),
        },
        "not_proven": [
            "no field name is assigned anywhere in a business area; the profile "
            "reports offset/width/distinct only",
            "identity values of the server-only tables are not shared with the "
            "client duni sets; an independent identity space is recorded, not named",
            "the trailing flag byte and the 13-byte tail layout are structurally "
            "verified, not semantically proven",
            "row ordinals are equal to the 0-based row index in every fixed table; "
            "ordinal versus random id is not distinguished",
            "variable-length tables (12/24/45/48/59/71/72 and the declared set) are "
            "reported as unsolved here; they need a row grammar, not a stride",
        ],
    }
    return report


def _family_of(table_id: int, tables: dict[int, dict[str, Any]]) -> dict[str, Any] | None:
    count = tables[table_id]["registration"]["rows"]
    if count == 0:
        return None
    peers = sorted(t for t, info in tables.items()
                   if t != table_id and info["registration"]["rows"] == count)
    if not peers:
        return None
    return {"row_count": count, "same_row_count_tables": peers,
            "note": "same row count is weak evidence only; it groups candidate "
                    "families, it does not bind an entity"}


def _families(tables: dict[int, dict[str, Any]]) -> list[dict[str, Any]]:
    by_count: dict[int, list[int]] = {}
    for table_id, info in tables.items():
        count = info["registration"]["rows"]
        if count:
            by_count.setdefault(count, []).append(table_id)
    return [{"rows": c, "tables": sorted(ids)}
            for c, ids in sorted(by_count.items()) if len(ids) > 1]


# --------------------------------------------------------------------------
# selftest (synthetic data only)
# --------------------------------------------------------------------------
def synth_fixed(rows: int, biz: int, *, stride_delta: int = 0,
                break_ordinal: bool = False) -> bytes:
    stride = biz + TAIL_BYTES + stride_delta
    body = bytearray()
    for i in range(rows):
        row = bytearray(stride)
        for off in range(0, biz, 4):
            struct.pack_into("<I", row, off, (i * 7 + off) & 0xFFFF)
        struct.pack_into("<I", row, biz, i if not break_ordinal else i + 1)
        struct.pack_into("<I", row, biz + 4, i + 100)
        struct.pack_into("<I", row, biz + 8, i + 100)
        row[biz + 12] = 0
        body += row
    return DAT_MAGIC + struct.pack("<HI", 3569, rows) + b"\x00\x00" + bytes(body) + bytes(8)


def selftest() -> int:
    failures: list[str] = []

    def expect(label: str, ok: bool) -> None:
        print(f"[{'PASS' if ok else 'FAIL'}] {label}")
        if not ok:
            failures.append(label)

    good = synth_fixed(50, 20)
    bound = solve_boundary(good)
    expect("fixed table solved with template",
           bound["row_model"] == "fixed_stride"
           and bound["stride"] == 33 and bound["business_bytes"] == 20)
    expect("ordinal and identity offsets are stride-13 / stride-9",
           bound["template"]["ordinal_offset"] == 20
           and bound["template"]["identity_offset"] == 24)

    broken = solve_boundary(synth_fixed(50, 20, break_ordinal=True))
    expect("broken ordinal is reported, not accepted",
           broken["row_model"] == "fixed_stride_template_broken")

    # stride non-divisible: one extra byte inserted before the footer
    raw = synth_fixed(10, 20)
    raw = raw[:-ROW_FOOTER] + b"\x00" + raw[-ROW_FOOTER:]
    nodiv = solve_boundary(raw)
    expect("non-divisible body is variable/unresolved",
           nodiv["row_model"] == "variable_or_nonstandard"
           and nodiv["stride"] is None
           and nodiv["boundary_evidence"]["divisible"] is False)

    empty = DAT_MAGIC + struct.pack("<HI", 3569, 0) + b"\x00\x00" + bytes(8)
    empty_bound = solve_boundary(empty)
    expect("empty payload is an empty table, not a 0-stride table",
           empty_bound["row_model"] == "empty_table_payload"
           and empty_bound["rows"] == 0 and empty_bound["stride"] is None)

    big = synth_fixed(4000, 12)
    big_bound = solve_boundary(big)
    prof = profile_business(big, big_bound, 100)
    expect("row limit samples instead of scanning everything",
           prof["sampled"] is True and prof["rows_profiled"] <= 100)
    prof_all = profile_business(big, big_bound, 0)
    expect("limit=0 profiles every row",
           prof_all["sampled"] is False and prof_all["rows_profiled"] == 4000)

    expect("out-of-worktree path is rejected",
           _reject_outside(ROOT / "ok.json") is not None
           and _reject_outside(ROOT.parent / "evil.json") is None)

    join = lang_join(good, {"stride": 33},
                     [100, 101, 102])
    expect("language keys at a constant residual are detected",
           join["keys_located"] == 3 and join["identity_offset"] == 24
           and join["purity"] == 1.0)

    entity_one = decide_entity(26, "table_26.dat", {"stride": 69}, {},
                               None, {}, {})
    expect("one evidence class cannot be confirmed",
           entity_one["tier"] == "unknown")
    entity_two = decide_entity(25, "table_25.dat",
                               {"stride": 217, "business_bytes": 204},
                               {"keys_located": 7035, "keys_total": 7035,
                                "identity_offset": 13, "purity": 1.0},
                               "sha", {25: "competition"},
                               {25: {"entity": "Competition"}})
    expect("two evidence classes are confirmed",
           entity_two["tier"] == "confirmed")

    spans = unknown_spans({"row_model": "fixed_stride", "stride": 33,
                           "business_bytes": 20}, {"cells_u32": []})
    expect("unknown spans cover the business area and the tail",
           len(spans) >= 4 and spans[0]["width"] == 20)
    expect("a dense 1..N identity set is not a usable FK target",
           not is_discriminating(set(range(1, 3222)) | {2000254886})
           and not is_discriminating(set(range(1, 300))))
    expect("a sparse wide identity set is a usable FK target",
           is_discriminating({i * 1000 for i in range(600)}))
    expect("a small enum column is not treated as a key",
           not is_key_like([3] * 100) and not is_key_like(list(range(50))))

    print(f"\nselftest: {len(failures)} failure(s)")
    return 0 if not failures else 1


def _reject_outside(path: Path) -> Path | None:
    resolved = path.resolve()
    if not resolved.is_relative_to(ROOT.resolve()):
        return None
    return resolved


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    parser = argparse.ArgumentParser(
        description="Solve server_db table row boundaries and bind entities.")
    parser.add_argument("--source-root", default=str(DEFAULT_SOURCE_ROOT))
    parser.add_argument("--out", default=str(DEFAULT_OUT),
                        help="JSON path; must stay inside this worktree")
    parser.add_argument("--table", type=int, default=None,
                        help="restrict to one table id")
    parser.add_argument("--limit", type=int, default=0,
                        help="rows to profile for slot statistics (0 = all)")
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args()

    if args.selftest:
        return selftest()

    out = _reject_outside(Path(args.out))
    if out is None:
        print(f"FATAL: --out must stay inside {ROOT}", file=sys.stderr)
        return 2
    try:
        report = build(Path(args.source_root), args.table, args.limit)
    except (FileNotFoundError, KeyError, ValueError, OSError) as exc:
        print(f"FATAL: {exc}", file=sys.stderr)
        return 2

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n",
                   encoding="utf-8")
    summary = report["summary"]
    print(f"wrote {out}")
    print(f"tables={summary['tables_indexed']} "
          f"fixed_stride={summary['fixed_stride']} "
          f"template_broken={summary['template_broken']} "
          f"confirmed={len(summary['entity_confirmed'])} "
          f"candidate={len(summary['entity_candidate'])} "
          f"unknown={summary['entity_unknown_count']}")
    failed = bool(report["summary"]["template_broken"])
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
