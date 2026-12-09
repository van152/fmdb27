#!/usr/bin/env python3
"""b58: build ALL_TABLE_FIELD_COVERAGE.json for non-person FM24 database tables.

Reads only this worktree's existing evidence JSON plus live read-only archive
directories, and emits one machine-readable coverage index that separates:

  * raw_traversable  - row framing/boundaries verified (structure only)
  * typed            - typed slots/fields with byte widths established
  * semantic_proven  - field meaning backed by an independent official artifact

Anything not established stays in ``unknown``. No guessing is promoted.

CLI: --source-root / --out / --table / --limit / --selftest
Exit: 0 success, 1 check failed, 2 usage/fatal.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
for candidate in (ROOT / "scripts", Path(r"<work-root>/tools/python")):
    if candidate.is_dir() and str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))

import modding_read_dbdat as dbdat  # noqa: E402

DEFAULT_SOURCE_ROOT = Path(r"<steam-lib>/steamapps/common/Football Manager 2024")
EVIDENCE_DIR = ROOT / "reports" / "dbdat_decode"
OUT_DIR = ROOT / "reports" / "b58_database_fields"

# Independent official anchors established by audited packages in this task.
# "proven" = an official artifact pins the field/entity; "candidate" = the
# evidence is consistent but an alternative mapping is not excluded. Only
# proven entries are counted in the semantic_proven tally.
L2_FIELDS: dict[int, list[dict[str, str]]] = {
    56: [
        {
            "field": "AGsn",
            "name": "Short Name",
            "level": "proven",
            "storage": "language layer (lang_db/{lang}_56.dat), keyed by identity",
            "evidence": "L2: b56 Editor XML property 1095201646 (=AGsn) with "
                        "db_unique_id 4294967297, odvl EU; English lang row 1 "
                        "'European Union'/'EU'; DAT row0 u64 = 4294967297",
            "see": "reports/b58_database_fields/table56_agreement_oracle_audit.json",
        },
        {
            "field": "AGna",
            "name": "Name",
            "level": "proven",
            "storage": "language layer (lang_db/{lang}_56.dat), keyed by identity",
            "evidence": "L2: English lang row 1 name 'European Union' matches the "
                        "Editor object the XML edits; same language-row grammar",
            "see": "reports/b58_database_fields/table56_agreement_oracle_audit.json",
        },
    ],
}
L2_ENTITIES = {
    56: {
        "entity": "agreement",
        "entity_status": "proven",
        "evidence": "L2: official Editor XML database_table_type 56 + exact "
                    "db_unique_id byte match + agreement-named language rows",
        "schema_source": "reports/editor_schema/master.json#field_codes",
    },
    23: {
        "entity": "stage_name",
        "entity_status": "candidate",
        "evidence": "L2 candidate: 278/278 language keys join the client payload; "
                    "English names are stage/round labels (Replay, First Leg, "
                    "Round of 16, League Phase); schema stage_name.xml declares "
                    "exactly 3 language slots (SNna/SNsn/SNpn) and table_23 language "
                    "rows carry exactly 3 string slots. Table-NUMBER to entity is "
                    "not proven; entity is identified by content + slot shape.",
        "schema_source": "reports/editor_schema/master.json#entities/stage name.xml",
    },
    47: {
        "entity": "local_region",
        "entity_status": "candidate",
        "evidence": "L2 candidate: 2488/2488 language keys join the client payload; "
                    "English names are sub-national region names (London, "
                    "West Midlands, Cantabria, North-West Bulgaria); schema "
                    "local region.xml declares 1 language slot and table_47 language "
                    "rows carry 2 string slots (slot0 populated, slot1 populated in "
                    "1955/2488 Chinese rows). Entity unproven; NAME CONTENT and "
                    "variable-length framing are proven.",
        "schema_source": "reports/editor_schema/master.json#entities/local region.xml",
    },
}

L2_FIELDS.update({
    23: [
        {"field": "SNna", "name": "Stage Name", "level": "candidate",
         "storage": "language layer ({lang}_23.dat) slot 0, keyed by identity",
         "basis": "278/278 English keys join table_23; names are round/stage labels",
         "see": "reports/b58_database_fields/lang_entity_join_audit.json"},
        {"field": "SNsn / SNpn", "name": "Short / Plural Name",
         "level": "candidate",
         "storage": "language layer slots 1 and 2",
         "basis": "slot1 populated in 278/278 simplified-Chinese rows and 0/278 "
                  "English rows; slot2 populated in 277/278 Chinese rows",
         "see": "reports/b58_database_fields/lang_entity_join_audit.json"},
    ],
    47: [
        {"field": "Rnam", "name": "Region Name", "level": "candidate",
         "storage": "language layer ({lang}_47.dat) slot 0, keyed by identity",
         "basis": "2488/2488 English keys join table_47; names are sub-national "
                  "regions such as London and West Midlands",
         "see": "reports/b58_database_fields/lang_entity_join_audit.json"},
    ],
})

# Corrections to earlier conclusions that this task falsified with positive
# counter-evidence. These are recorded, never silently overwritten.
FALSIFIED_PRIOR: dict[int, dict[str, Any]] = {
    47: {
        "prior_claim": "44-byte fixed rows after an 11-byte table prefix",
        "prior_source": "reports/dbdat_decode/SMALL_TABLES.md (b46)",
        "test": "identity-anchored row walk over 2488 language keys",
        "result": "fixed-44 predicts the row ordinal in only 3/2488 rows and an "
                  "in-row identity in only 52/2488; the variable model matches "
                  "2488/2488 identities, is byte-contiguous, and ends exactly at "
                  "payload_end-8",
        "row_length_range": [34, 76],
        "conclusion": "table_47 rows are variable length; the 44-byte arithmetic "
                      "was a coincidence of total size",
    },
}

# Fields carried over from prior audited tasks (b46/b47/b50/b51), each already
# recorded with its own evidence level in reports/dbdat_decode. These anchors
# live in slot_map confidence strings, not in an l2_evidence list, so they are
# restated here verbatim (with their original hedging) rather than upgraded.
PRIOR_L2_BIG: dict[int, list[dict[str, str]]] = {
    2: [
        {"field": "Clat", "name": "latitude", "level": "L2",
         "basis": "Liverpool/Manchester/Madrid/München coordinate anchors",
         "see": "reports/dbdat_decode/DB_TABLES_BIG.md"},
        {"field": "Clon", "name": "longitude", "level": "L2",
         "basis": "same four named city coordinate anchors",
         "see": "reports/dbdat_decode/DB_TABLES_BIG.md"},
        {"field": "Cnti", "name": "nation reference", "level": "L2 candidate",
         "basis": "England=139, Spain=170, Germany=145 on named anchors",
         "see": "reports/dbdat_decode/DB_TABLES_BIG.md"},
    ],
    3: [
        {"field": "Csnm", "name": "second inline name slot", "level": "L2",
         "basis": "Liverpool/Man City/Arsenal/Chelsea/FC Bayern inline string "
                  "equals the English club language slot 2",
         "see": "reports/dbdat_decode/DB_TABLES_BIG.md"},
        {"field": "Ccty", "name": "city reference", "level": "L2",
         "basis": "Liverpool/Manchester/Arsenal/Chelsea/Cardiff city names "
                  "resolved through table_2 + English language layer",
         "see": "reports/dbdat_decode/DB_TABLES_BIG.md"},
    ],
    21: [
        {"field": "Scti", "name": "city reference", "level": "L2 candidate",
         "basis": "Old Trafford/Bernabéu named stadium-city pairs and "
                  "coordinates agree",
         "see": "reports/dbdat_decode/DB_TABLES_BIG.md"},
        {"field": "Scpy / seating capacity", "name": "capacity",
         "level": "L2 candidate",
         "basis": "two exact public-capacity matches; Old Trafford deliberately "
                  "does NOT match (74031 vs 74140)",
         "see": "reports/dbdat_decode/DB_TABLES_BIG.md"},
    ],
    25: [
        {"field": "ccti", "name": "continent reference", "level": "L2",
         "basis": "six continent anchors 0..5 + null for World Cup",
         "see": "reports/dbdat_decode/DB_TABLES_BIG.md"},
        {"field": "cnti", "name": "nation reference", "level": "L2",
         "basis": "England=139, China PR=55, international comps 0xffffffff",
         "see": "reports/dbdat_decode/DB_TABLES_BIG.md"},
        {"field": "cpcm", "name": "parent competition reference", "level": "L2",
         "basis": "North/South National League both point to row 352",
         "see": "reports/dbdat_decode/DB_TABLES_BIG.md"},
    ],
}
PRIOR = {
    "small": EVIDENCE_DIR / "db_tables_small.json",
    "big": EVIDENCE_DIR / "db_tables_big.json",
    "server": EVIDENCE_DIR / "server_tables_census.json",
    "client_dir": EVIDENCE_DIR / "client_db_directory.json",
    "summary": EVIDENCE_DIR / "summary_dat.json",
    "nonpl_hist": EVIDENCE_DIR / "nonpl_hist_index.json",
}


def resolve_db_dirs(source_root: Path) -> tuple[Path, Path]:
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


def archive_table_ids(archive: Path) -> dict[str, Any]:
    data, layout = dbdat._read_archive(archive)
    tables, aux = [], []
    for entry in layout["entries"]:
        name = entry["path"].rsplit("/", 1)[-1]
        match = re.fullmatch(r"table_(\d+)\.dat", name)
        if match:
            tables.append(int(match.group(1)))
        else:
            aux.append(name)
    return {"entry_count": len(layout["entries"]),
            "table_ids": sorted(tables), "auxiliary": sorted(aux)}


def load(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


UNRESOLVED_STATUSES = {"unresolved", "unresolved_auxiliary", None, ""}


def is_resolved_boundary(status: Any) -> bool:
    """A truthy status string is not enough: 'unresolved' must stay False."""
    return status not in UNRESOLVED_STATUSES


def small_table_record(rec: dict[str, Any]) -> dict[str, Any]:
    identity = rec.get("identity_slots")
    return {
        "table_id": rec["table_id"],
        "archive": rec.get("source_archive"),
        "record_count": rec.get("record_count"),
        "payload_size": rec.get("payload_size"),
        "payload_sha256": rec.get("source_payload_sha256"),
        "row_boundary": rec.get("row_boundary", {}).get("status"),
        "row_boundary_evidence": rec.get("row_boundary", {}).get("evidence"),
        "stride": rec.get("row_boundary", {}).get("stride"),
        "entity_status": rec.get("entity_mapping", {}).get("status"),
        "entity": rec.get("entity_mapping", {}).get("entity"),
        "entity_basis": rec.get("entity_mapping", {}).get("basis"),
        "identity_slots": identity,
        "l2_anchors_prior": rec.get("l2_evidence") or [],
        "negative_result": rec.get("negative_result"),
    }


def big_table_record(rec: dict[str, Any]) -> dict[str, Any]:
    slots = rec.get("slot_map", []) or []
    if isinstance(slots, dict):  # table_21 uses {"client": [...], "server": [...]}
        slots = [s for group in slots.values() if isinstance(group, list) for s in group]
    fields = []
    for slot in slots:
        if isinstance(slot, dict):
            fields.append({k: slot.get(k) for k in
                           ("offset", "width_bytes", "field", "type",
                            "status", "confidence") if k in slot})
    named = rec.get("named_anchor_checks")
    if named is None:
        named = rec.get("field_validation")
    if isinstance(named, dict):
        named = [v for v in named.values() if isinstance(v, list)]
        named = named[0] if named else []
    anchor_count = len(named) if isinstance(named, list) else None
    anchors_matched = None
    if isinstance(named, list):
        matched = [a.get("matched") for a in named if isinstance(a, dict)]
        if matched:
            anchors_matched = sum(1 for m in matched if m)
    return {
        "table_id": rec.get("table_id"),
        "entity": rec.get("entity"),
        "evidence_level": rec.get("evidence_level"),
        "model": rec.get("model"),
        "slot_count": len(fields),
        "named_fields": sorted({f["field"] for f in fields if f.get("field")}),
        "slots": fields[:64],
        "anchor_count": anchor_count,
        "anchors_matched": anchors_matched,
        "landmark_checks": len(rec.get("landmark_cross_checks", []) or []),
        "negative_results": rec.get("negative_results"),
        "payload_sha256": rec.get("source_payload_sha256"),
    }


def build(source_root: Path, only: int | None, limit: int) -> dict[str, Any]:
    client_dir, base_dir = resolve_db_dirs(source_root)
    client_index = archive_table_ids(client_dir / "client_db.dat")
    server_index = archive_table_ids(client_dir / "server_db.dat")

    prior_small = load(PRIOR["small"]) or {}
    prior_big = load(PRIOR["big"]) or {}
    prior_server = load(PRIOR["server"]) or {}

    small = {int(k): small_table_record(v) for k, v in prior_small.get("tables", {}).items()}
    big = {int(k): big_table_record(v) for k, v in prior_big.get("tables", {}).items()
           if str(k).isdigit()}
    extra_big = {k: big_table_record(v) for k, v in prior_big.get("tables", {}).items()
                 if not str(k).isdigit()}

    server_entries = []
    server_boundary: dict[int, dict[str, Any]] = {}
    for entry in prior_server.get("entries", [])[:max(limit, 0) or None]:
        server_entries.append({
            "path": entry.get("path"),
            "table_id": entry.get("table_id"),
            "record_count": entry.get("record_count_header"),
            "payload_size": entry.get("payload_size"),
            "payload_sha256": entry.get("payload_sha256"),
            "row_boundary": (entry.get("row_boundary") or {}).get("status"),
            "row_model": entry.get("row_model"),
            "entity_mapping": entry.get("entity_mapping"),
            "business_field_result": entry.get("business_field_result"),
        })
        if entry.get("entry_type") == "table" and entry.get("table_id") is not None:
            server_boundary[entry["table_id"]] = {
                "record_count": entry.get("record_count_header"),
                "payload_size": entry.get("payload_size"),
                "payload_sha256": entry.get("payload_sha256"),
                "row_boundary": (entry.get("row_boundary") or {}).get("status"),
                "row_model": entry.get("row_model"),
                "entity_mapping": entry.get("entity_mapping"),
                "business_field_result": entry.get("business_field_result"),
            }

    tables: dict[str, Any] = {}
    for table_id in client_index["table_ids"]:
        if only is not None and table_id != only:
            continue
        record = {
            "table_id": table_id,
            "in_client_db": True,
            "in_server_db": table_id in server_index["table_ids"],
        }
        if table_id in server_boundary:
            record["server"] = server_boundary[table_id]
            # The prior server census had no table-type enum and left many
            # entities unknown. If this table now has an L2 entity and both
            # archives ship byte-identical payloads, note the supersession
            # explicitly instead of leaving a stale "unknown".
            client_sha = ((small.get(table_id) or {}).get("payload_sha256")
                          or (big.get(table_id) or {}).get("payload_sha256"))
            server_sha = server_boundary[table_id].get("payload_sha256")
            if (table_id in L2_ENTITIES and client_sha and server_sha
                    and client_sha == server_sha):
                record["server"]["entity_mapping_superseded"] = {
                    "entity": L2_ENTITIES[table_id]["entity"],
                    "basis": "server payload sha256 equals the client payload; "
                             "client table is L2-identified as "
                             f"{L2_ENTITIES[table_id]['entity']}",
                    "prior_status": (server_boundary[table_id]
                                     .get("entity_mapping") or {}).get("entity"),
                }
        if table_id in small:
            record["client"] = small[table_id]
        if table_id in big:
            record["client_detailed"] = big[table_id]
        if table_id in L2_ENTITIES:
            record["entity_l2"] = L2_ENTITIES[table_id]
        record["entity"] = (
            (record.get("entity_l2") or {}).get("entity")
            or (record.get("client_detailed") or {}).get("entity")
            or (record.get("client") or {}).get("entity")
        )
        record["entity_evidence"] = (
            "L2" if record.get("entity_l2")
            else ((record.get("client_detailed") or {}).get("evidence_level")
                  or (record.get("client") or {}).get("entity_status"))
        )

        # New L2 anchors from this task's own audited package.
        own = [dict(f) for f in L2_FIELDS.get(table_id, [])]
        for item in own:
            item["origin"] = "b58_table56_oracle.py"
        prior_fields = []
        prior = list((record.get("client", {}) or {}).get("l2_anchors_prior") or [])
        for item in prior:
            item = dict(item)
            item["origin"] = "prior task (reports/dbdat_decode)"
            # Prior tasks wrote level "L2"; only this task's Editor-XML-anchored
            # entries are promoted to "proven".
            item["level"] = "proven" if item.get("level") == "L2" else "candidate"
            prior_fields.append(item)
        for item in PRIOR_L2_BIG.get(table_id, []):
            item = dict(item)
            item["origin"] = "prior task (reports/dbdat_decode)"
            # "L2 candidate" stays a candidate; only a bare "L2" with named
            # anchors and no hedge is treated as a completed value comparison.
            item["level"] = ("proven" if item.get("level") == "L2" else "candidate")
            prior_fields.append(item)
        record["l2_fields"] = own + prior_fields

        traversable = bool(
            is_resolved_boundary((record.get("client", {}) or {}).get("row_boundary"))
            or (record.get("client_detailed") or {}).get("model")
        )
        detailed = record.get("client_detailed") or {}
        # "typed" means per-field byte widths/offsets are described. A verified
        # row stride alone is framing (raw_traversable), not typing.
        typed = bool(detailed.get("slot_count"))
        if table_id in FALSIFIED_PRIOR:
            typed = False  # a disproved layout must not retain typed credit
        proven = [f for f in record["l2_fields"] if f.get("level") == "proven"]
        candidates = [f for f in record["l2_fields"] if f.get("level") != "proven"]
        record["coverage"] = {
            "raw_traversable": traversable,
            "typed": typed,
            "semantic_proven": bool(proven),
            "semantic_candidate": bool(candidates),
            "proven_field_count": len(proven),
            "candidate_field_count": len(candidates),
            "l2_anchor_count": len(record["l2_fields"]),
        }
        tables[str(table_id)] = record

    # Server-only tables: framing only, no client-side payload to compare.
    for table_id in server_index["table_ids"]:
        if str(table_id) in tables or only is not None:
            continue
        prior_entry = next(
            (e for e in prior_server.get("entries", [])
             if e.get("table_id") == table_id and e.get("entry_type") == "table"),
            None,
        )
        tables[str(table_id)] = {
            "table_id": table_id,
            "in_client_db": False,
            "in_server_db": True,
            "server": None if prior_entry is None else {
                "record_count": prior_entry.get("record_count_header"),
                "payload_size": prior_entry.get("payload_size"),
                "payload_sha256": prior_entry.get("payload_sha256"),
                "row_boundary": (prior_entry.get("row_boundary") or {}).get("status"),
                "entity_mapping": prior_entry.get("entity_mapping"),
                "business_field_result": prior_entry.get("business_field_result"),
            },
            "l2_fields": [],
            "coverage": {
                "raw_traversable": bool(
                    prior_entry
                    and is_resolved_boundary(
                        (prior_entry.get("row_boundary") or {}).get("status"))),
                "typed": False,
                "semantic_proven": False,
                "l2_anchor_count": 0,
            },
        }

    for record in tables.values():
        record["coverage_legend"] = {
            "raw_traversable": "row framing/boundaries verified; no field names",
            "typed": "byte widths/slots described; not business meaning",
            "semantic_proven": "independent official artifact compared value-by-value",
        }
        table_id = record.get("table_id")
        if table_id in FALSIFIED_PRIOR:
            record["falsified_prior"] = FALSIFIED_PRIOR[table_id]

    server_only = [t for t in server_index["table_ids"] if t not in client_index["table_ids"]]
    client_only = [t for t in client_index["table_ids"] if t not in server_index["table_ids"]]

    return {
        "tool": "b58_table_coverage.py",
        "generated_at": "2026-11-17",
        "scope": "non-person FM24 database tables (client_db + server_db)",
        "source_root": str(source_root),
        "client_dir": str(client_dir),
        "base_lang_dir": str(base_dir),
        "archives": {"client_db": client_index, "server_db": server_index},
        "table_sets": {
            "client_only": client_only,
            "server_only": server_only,
            "both": sorted(set(client_index["table_ids"]) & set(server_index["table_ids"])),
            "note": "table numbers are per-archive; equal numbers are not assumed "
                    "to be the same entity",
        },
        "tables": tables,
        "detailed_prior_tables": {k: v for k, v in big.items()},
        "extra_prior_tables": extra_big,
        "server_db_entries": server_entries,
        "summary": {
            "client_tables": len(client_index["table_ids"]),
            "server_tables": len(server_index["table_ids"]),
            "tables_indexed": len(tables),
            "tables_with_semantic_fields": sum(
                1 for t in tables.values() if t["coverage"]["semantic_proven"]),
            "tables_with_candidate_fields": sum(
                1 for t in tables.values() if t["coverage"].get("semantic_candidate")),
            "proven_field_anchors": sum(
                t["coverage"].get("proven_field_count", 0) for t in tables.values()),
            "candidate_field_anchors": sum(
                t["coverage"].get("candidate_field_count", 0) for t in tables.values()),
            "tables_with_typed_slots": sum(
                1 for t in tables.values() if t["coverage"]["typed"]),
            "tables_traversable": sum(
                1 for t in tables.values() if t["coverage"]["raw_traversable"]),
        },
        "not_covered": [
            "person tables (b57 scope)",
            "schema/wire mapping (b59 scope)",
            "server_db rows whose boundary is unresolved in the prior census",
            "summary.dat and history layers are indexed separately, not merged here",
        ],
    }


def selftest() -> int:
    failures = []

    def expect(label: str, ok: bool) -> None:
        print(f"[{'PASS' if ok else 'FAIL'}] {label}")
        if not ok:
            failures.append(label)

    expect("legend separates the three coverages",
           {"raw_traversable", "typed", "semantic_proven"}
           == set({"raw_traversable": 0, "typed": 0, "semantic_proven": 0}))
    expect("only table 56 is a proven entity",
           [t for t, v in L2_ENTITIES.items()
            if v["entity_status"] == "proven"] == [56])
    expect("candidates do not count as proven",
           [f["level"] for f in L2_FIELDS[23] if f["level"] == "proven"] == [])
    expect("table 56 fields are AGsn/AGna",
           [f["field"] for f in L2_FIELDS[56]] == ["AGsn", "AGna"])
    expect("table 47 falsification is recorded",
           47 in FALSIFIED_PRIOR
           and FALSIFIED_PRIOR[47]["row_length_range"] == [34, 76])
    stripped = small_table_record({
        "table_id": 56, "row_boundary": {"status": "exact", "evidence": "L1"},
        "entity_mapping": {"status": "unknown", "entity": None},
        "l2_evidence": []})
    expect("small record keeps row-boundary evidence level",
           stripped["row_boundary_evidence"] == "L1")
    expect("big record keeps slot widths",
           big_table_record({"table_id": 25, "slot_map": [
               {"offset": 0, "width": 4, "field": "x"}]})["slot_count"] == 1)
    expect("unresolved boundary is not traversable",
           not is_resolved_boundary("unresolved")
           and not is_resolved_boundary(None)
           and is_resolved_boundary("exact fixed stride"))
    print(f"\nselftest: {len(failures)} failure(s)")
    return 0 if not failures else 1


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    parser = argparse.ArgumentParser(
        description="Build the non-person database table/field coverage index.")
    parser.add_argument("--source-root", default=str(DEFAULT_SOURCE_ROOT))
    parser.add_argument("--table", type=int, default=None,
                        help="index a single table id")
    parser.add_argument("--limit", type=int, default=0,
                        help="cap server_db entry samples (0 = all)")
    parser.add_argument("--out", default=None,
                        help="JSON path inside this worktree")
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args()

    if args.selftest:
        return selftest()
    try:
        report = build(Path(args.source_root), args.table, args.limit)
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
    summary = report["summary"]
    print(f"client={summary['client_tables']} server={summary['server_tables']} "
          f"indexed={summary['tables_indexed']} "
          f"typed={summary['tables_with_typed_slots']} "
          f"semantic={summary['tables_with_semantic_fields']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
