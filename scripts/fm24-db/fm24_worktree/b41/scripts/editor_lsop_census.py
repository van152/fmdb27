#!/usr/bin/env python3
"""Census DBC lsop and record-operation opcodes across the task corpus.

Read-only: consumes decoded DBC JSON plus the extracted tmc. member and writes
only under reports/editor_gen when --output/--markdown are provided.
"""
from __future__ import annotations
import argparse
import collections
import json
import struct
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DBC_DIR = ROOT / "reports" / "editor_fmf" / "dbc_decoded"
USER_STEMS = [
    "世界0.25", "世界0.25a", "世界0.26", "世界0.26.1", "世界0.26.2",
    "世界0.26.2-test", "世界0.3", "世界0.3.1", "世界0.3.2",
    "中国入欧洲", "工农杯", "英格兰入欧+无劳工证+12-5",
]
OFFICIAL_STEM = "Stadium improvements"
CMT_PATH = ROOT / "reports" / "save_decode" / "extracted" / "1 1-大连人" / "1 1-大连人" / "person_db_changes.cmt"
OPCODES = {"ADDR", "COPY", "DELE"}
STATIC_LSOP_BRANCHES = {0, 1, 2, 3, 4, 5}


def value(node: Any) -> Any:
    return node.get("value") if isinstance(node, dict) else node


def fields(node: Any) -> dict[str, Any]:
    if not isinstance(node, dict):
        return {}
    result = {}
    for field in node.get("fields", []):
        if isinstance(field, dict) and field.get("field_code_reversed_candidate"):
            result[str(field["field_code_reversed_candidate"])] = field.get("value")
    return result


def fourcc(node: Any) -> str:
    raw = value(node)
    try:
        number = int(raw) & 0xFFFFFFFF
        data = number.to_bytes(4, "big")
        if all(0x20 <= b <= 0x7E for b in data):
            return data.decode("ascii")
    except (TypeError, ValueError, OverflowError):
        pass
    return str(raw)


def _inc(counter: collections.Counter, key: Any) -> None:
    counter[str(key)] += 1


def _analyze_dbc(path: Path, source_kind: str, table_map: dict[str, str]) -> dict[str, Any]:
    decoded = json.loads(path.read_text(encoding="utf-8"))
    rows = decoded.get("db_changes_table", {}).get("records", [])
    opcode = collections.Counter()
    opcode_entity = collections.Counter()
    opcode_shape = collections.Counter()
    opcode_lsop = collections.Counter()
    lsop = collections.Counter()
    lsop_entity = collections.Counter()
    lsop_property = collections.Counter()
    lsop_shape = collections.Counter()
    nonopcode_no_lsop = 0
    all_property = collections.Counter()
    dtty = collections.Counter()
    for row in rows:
        top = fields(row)
        table_num = value(top.get("dtty"))
        entity = table_map.get(str(table_num), f"dtty={table_num}")
        prop = fourcc(top.get("prty"))
        payload = top.get("nwvl")
        payload_fields = fields(payload)
        _inc(all_property, prop)
        _inc(dtty, f"{table_num}:{entity}")
        if prop in OPCODES:
            _inc(opcode, prop)
            _inc(opcode_entity, f"{prop}|{table_num}|{entity}")
            _inc(opcode_shape, f"{prop}|dtty={table_num}|payload={','.join(sorted(payload_fields)) or payload.get('wire_type', 'scalar') if isinstance(payload, dict) else type(payload).__name__}")
            _inc(opcode_lsop, f"{prop}|{'lsop=' + str(value(payload_fields.get('lsop'))) if payload_fields.get('lsop') is not None else 'lsop-absent'}")
            continue
        raw_lsop = value(payload_fields.get("lsop"))
        if raw_lsop is None:
            nonopcode_no_lsop += 1
            continue
        _inc(lsop, raw_lsop)
        _inc(lsop_entity, f"{raw_lsop}|{table_num}|{entity}")
        _inc(lsop_property, f"{raw_lsop}|{entity}|{prop}")
        old = fields(payload_fields.get("olvl"))
        new = fields(payload_fields.get("valu"))
        _inc(lsop_shape, f"lsop={raw_lsop}|nwvl={','.join(sorted(payload_fields))}|olvl={','.join(sorted(old))}|valu={','.join(sorted(new)) if new else ('record-empty' if isinstance(payload_fields.get('valu'), dict) and payload_fields['valu'].get('wire_type') == '0x0a' else 'scalar-or-absent')}")
    return {
        "source": path.name,
        "source_kind": source_kind,
        "record_count": len(rows),
        "property_code_counts": dict(sorted(all_property.items())),
        "dtty_entity_counts": dict(sorted(dtty.items())),
        "opcode_counts": dict(sorted(opcode.items())),
        "opcode_by_dtty_entity": dict(sorted(opcode_entity.items())),
        "opcode_payload_shapes": dict(sorted(opcode_shape.items())),
        "opcode_lsop_cooccurrence": dict(sorted(opcode_lsop.items())),
        "lsop_counts": {str(k): v for k, v in sorted(lsop.items(), key=lambda p: str(p[0]))},
        "lsop_by_dtty_entity": dict(sorted(lsop_entity.items())),
        "lsop_by_entity_property": dict(sorted(lsop_property.items())),
        "lsop_record_shapes": dict(sorted(lsop_shape.items())),
        "regular_records_without_nested_lsop": nonopcode_no_lsop,
    }


def _analyze_cmt(path: Path, table_map: dict[str, str]) -> dict[str, Any]:
    sys.path.insert(0, str(ROOT / "scripts"))
    from modding_decode_dbc import PayloadReader  # shared typed-value reader; no decoder edits
    data = path.read_bytes()
    if len(data) < 12 or data[2:6] != b"tmc.":
        raise ValueError("CMT input has no tmc. header")
    version, count = struct.unpack_from("<HI", data, 6)
    reader = PayloadReader(data)
    reader.pos = 12
    opcode = collections.Counter()
    opcode_entity = collections.Counter()
    property_counts = collections.Counter()
    dtty = collections.Counter()
    lsop_found = 0
    nwvl_types = collections.Counter()
    dele_new_value = collections.Counter()
    field_shapes = collections.Counter()
    for _ in range(count):
        node = reader.value()
        row = fields(node)
        table_num = value(row.get("dtty"))
        entity = table_map.get(str(table_num), f"dtty={table_num}")
        prop = fourcc(row.get("prty"))
        _inc(property_counts, prop)
        _inc(dtty, f"{table_num}:{entity}")
        if prop in OPCODES:
            _inc(opcode, prop)
            _inc(opcode_entity, f"{prop}|{table_num}|{entity}")
        nwvl = row.get("nwvl")
        wire = nwvl.get("wire_type", "missing") if isinstance(nwvl, dict) else type(nwvl).__name__
        _inc(nwvl_types, wire)
        if prop == "DELE":
            _inc(dele_new_value, f"{wire}|{value(nwvl)}")
        if isinstance(nwvl, dict) and isinstance(nwvl.get("fields"), list):
            if "lsop" in fields(nwvl):
                lsop_found += 1
        if isinstance(node, dict):
            _inc(field_shapes, ",".join(sorted(fields(node))))
    if reader.pos != len(data):
        raise ValueError(f"CMT trailing bytes: {len(data)-reader.pos}")
    return {
        "source": str(path.relative_to(ROOT)),
        "source_kind": "tmc.person_db_changes.cmt",
        "record_count": count,
        "version": version,
        "fully_consumed": reader.pos == len(data),
        "consumed_bytes": reader.pos,
        "record_field_shapes": dict(sorted(field_shapes.items())),
        "property_code_counts": dict(sorted(property_counts.items())),
        "dtty_entity_counts": dict(sorted(dtty.items())),
        "opcode_counts": dict(sorted(opcode.items())),
        "opcode_by_dtty_entity": dict(sorted(opcode_entity.items())),
        "opcode_new_value_shapes": dict(sorted(dele_new_value.items())),
        "nwvl_wire_type_counts": dict(sorted(nwvl_types.items())),
        "records_with_nested_lsop": lsop_found,
        "lsop_counts": {},
        "note": "tmc. rows use dtty/duni/prty/nwvl/vers/UpAC, not DBC's chcd nwvl={id,lsop,...} envelope; lsop is not present.",
    }


def build_report() -> dict[str, Any]:
    property_map = json.loads((ROOT / "reports" / "editor_gen" / "property_map.json").read_text(encoding="utf-8"))
    table_map = {str(k): str(v.get("entity")) for k, v in property_map.get("database_table_type_map", {}).items() if isinstance(v, dict) and v.get("entity")}
    dbcs = [_analyze_dbc(DBC_DIR / f"{stem}.json", "user" if stem != OFFICIAL_STEM else "official", table_map)
            for stem in USER_STEMS]
    official = _analyze_dbc(DBC_DIR / f"{OFFICIAL_STEM}.json", "official", table_map)
    cmt = _analyze_cmt(CMT_PATH, table_map)
    aggregate_opcode = collections.Counter()
    aggregate_opcode_cross = collections.Counter()
    aggregate_lsop = collections.Counter()
    aggregate_lsop_cross = collections.Counter()
    aggregate_opcode_lsop = collections.Counter()
    aggregate_dbc_records = 0
    for src in dbcs + [official]:
        aggregate_dbc_records += src["record_count"]
        aggregate_opcode.update(src["opcode_counts"])
        aggregate_opcode_cross.update(src["opcode_by_dtty_entity"])
        aggregate_lsop.update({int(k): v for k, v in src["lsop_counts"].items()})
        aggregate_lsop_cross.update(src["lsop_by_dtty_entity"])
        aggregate_opcode_lsop.update(src["opcode_lsop_cooccurrence"])
    all_sources_opcode = collections.Counter(aggregate_opcode)
    all_sources_opcode.update(cmt["opcode_counts"])
    return {
        "tool": "editor_lsop_census.py",
        "corpus": {
            "user_profile_count": len(dbcs),
            "user_profiles": [{"source": x["source"], "records": x["record_count"]} for x in dbcs],
            "official_source": {"source": official["source"], "records": official["record_count"]},
            "cmt_source": {"source": cmt["source"], "records": cmt["record_count"], "fully_consumed": cmt["fully_consumed"]},
            "dbc_records_total": aggregate_dbc_records,
            "all_three_sources_records": aggregate_dbc_records + cmt["record_count"],
        },
        "operation_model": {
            "opcodes_are_prty_values": sorted(OPCODES),
            "lsop_is_nested_in_dbc_nwvl": True,
            "static_lsop_branch_values": sorted(STATIC_LSOP_BRANCHES),
            "cmt_has_lsop": False,
            "opcode_lsop_cooccurrence_in_dbc": dict(sorted(aggregate_opcode_lsop.items())),
        },
        "aggregate": {
            "dbc_opcode_by_source_kind": {"user": dict(collections.Counter({k: sum(x["opcode_counts"].get(k, 0) for x in dbcs) for k in sorted(OPCODES)})),
                                           "official": official["opcode_counts"],
                                           "cmt": cmt["opcode_counts"]},
            "all_dbc_opcode_counts": dict(sorted(aggregate_opcode.items())),
            "all_sources_opcode_counts": dict(sorted(all_sources_opcode.items())),
            "all_dbc_opcode_by_dtty_entity": dict(sorted(aggregate_opcode_cross.items())),
            "all_dbc_lsop_counts": {str(k): v for k, v in sorted(aggregate_lsop.items())},
            "all_dbc_lsop_by_dtty_entity": dict(sorted(aggregate_lsop_cross.items())),
            "dbc_regular_records_without_nested_lsop": sum(x["regular_records_without_nested_lsop"] for x in dbcs + [official]),
            "dbc_opcode_records_with_lsop": sum(v for k, v in aggregate_opcode_lsop.items() if "lsop-absent" not in k),
        },
        "static_lsop_branch_observation": {
            str(branch): {"corpus_count": aggregate_lsop.get(branch, 0), "observation": "seen" if aggregate_lsop.get(branch, 0) else "语料未见"}
            for branch in sorted(STATIC_LSOP_BRANCHES)
        },
        "sources": {"user_profiles": dbcs, "official": official, "cmt": cmt},
    }


def markdown(report: dict[str, Any]) -> str:
    agg = report["aggregate"]
    out = ["# LSOP / DBC opcode corpus census", "", "Read-only corpus counts from decoded DBC JSON and the extracted tmc. member.", "",
           "## Corpus", "", "| 来源 | 记录数 |", "|---|---:|"]
    for row in report["corpus"]["user_profiles"]:
        out.append(f"| 用户 `{row['source']}` | {row['records']:,} |")
    out += [f"| 官方 `{report['corpus']['official_source']['source']}` | {report['corpus']['official_source']['records']:,} |",
            f"| 存档 CMT `{Path(report['corpus']['cmt_source']['source']).name}` | {report['corpus']['cmt_source']['records']:,} |",
            f"| DBC 合计 | {report['corpus']['dbc_records_total']:,} |",
            f"| 三来源合计 | {report['corpus']['all_three_sources_records']:,} |", "",
            "## Opcode / lsop overview", "",
            "`ADDR`/`COPY`/`DELE` are `prty` record opcodes, not schema property codes. DBC `lsop` is nested in `nwvl`; CMT's tmc. envelope has no nested `lsop`.", "",
            "### Opcode frequencies", "", "| opcode | 12 用户 DBC | 官方 DBC | CMT |", "|---|---:|---:|---:|"]
    users = agg["dbc_opcode_by_source_kind"]["user"]
    for op in sorted(OPCODES):
        out.append(f"| `{op}` | {users.get(op,0):,} | {agg['dbc_opcode_by_source_kind']['official'].get(op,0):,} | {agg['dbc_opcode_by_source_kind']['cmt'].get(op,0):,} |")
    out += ["", "### lsop values", "", "| lsop | 12 用户 + 官方 DBC | 执行器分支 | 观察 |", "|---:|---:|---|---|"]
    for key, data in report["static_lsop_branch_observation"].items():
        branch=int(key)
        out.append(f"| {branch} | {agg['all_dbc_lsop_counts'].get(key,0):,} | `sub_141430CE0` case {branch} | {data['observation']} |")
    out += ["", "### Opcode × `dtty` entity", "", "| opcode | dtty | entity | frequency (user+official DBC) |", "|---|---:|---|---:|"]
    for key, count in agg["all_dbc_opcode_by_dtty_entity"].items():
        op, dt, entity = key.split("|",2)
        out.append(f"| `{op}` | {dt} | {entity} | {count:,} |")
    out += ["", "### lsop × `dtty` entity", "", "| lsop | dtty | entity | frequency (user+official DBC) |", "|---:|---:|---|---:|"]
    for key, count in agg["all_dbc_lsop_by_dtty_entity"].items():
        operation, dt, entity = key.split("|",2)
        out.append(f"| {operation} | {dt} | {entity} | {count:,} |")
    out += ["", "## Interpretation", "",
            "`ADDR`/`COPY`/`DELE` do not co-occur with the DBC `lsop` envelope in the observed DBC corpus; they carry operation-specific `nwvl` values. The CMT `DELE` rows are separate: `prty=DELE`, `nwvl=true`, with the outer `(dtty=1,duni)` person key; CMT has no `lsop` field.",
            "The 83,150 regular DBC rows without nested `lsop` are not malformed: scalar and whole-record writes use direct `nwvl` values. `lsop` is present only on the list-operation envelope forms.", "",
            "Raw per-source distributions and payload-shape histograms are in `LSOP_CENSUS.json`.", ""]
    return "\n".join(out)


def main() -> int:
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,default=ROOT/"reports"/"editor_gen"/"LSOP_CENSUS.json")
    parser.add_argument("--markdown",type=Path,default=ROOT/"reports"/"editor_gen"/"LSOP_CENSUS.md")
    args=parser.parse_args()
    report=build_report()
    for path, text in ((args.output,json.dumps(report,ensure_ascii=False,indent=2)+"\n"),(args.markdown,markdown(report))):
        destination=path if path.is_absolute() else ROOT/path
        if not destination.resolve().is_relative_to(ROOT.resolve()): raise SystemExit("output must remain under workspace")
        destination.parent.mkdir(parents=True,exist_ok=True); destination.write_text(text,encoding="utf-8")
        print("wrote",destination)
    return 0
if __name__=="__main__": raise SystemExit(main())
