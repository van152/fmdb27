"""Coverage estimate aggregation (scratch, read-only over reports/).

Aggregates server_tables_census.json + db_tables_big.json + editor_schema/master.json
into a layered coverage picture. No game/editor involvement; L1 bookkeeping only.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def load(rel: str):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def main() -> int:
    census = load("reports/dbdat_decode/server_tables_census.json")
    big = load("reports/dbdat_decode/db_tables_big.json")
    master = load("reports/editor_schema/master.json")
    es = master["entity_summary"]

    # ---- entity field counts for the tables we can name
    entity_fields = {}
    for key, val in es.items():
        entity_fields[key] = val["field_count"]

    print("== schema field counts (mapped entities) ==")
    for name in [
        "city.xml#city",
        "club.xml#club",
        "comp.xml#comp",
        "team.xml#team",
        "stadium.xml#stad",
        "nation.xml#nati",
        "language.xml#lang",
        "currency.xml#curr",
        "media source.xml#mdso",
    ]:
        print(f"  {name}: {entity_fields.get(name)}")

    # ---- census aggregation: numeric tables only
    entries = [e for e in census["entries"] if e["entry_type"] == "table"]
    aux = [e for e in census["entries"] if e["entry_type"] == "auxiliary"]
    print(f"\n== census: {len(entries)} numeric tables, {len(aux)} auxiliary members ==")

    from collections import Counter

    tiers = Counter(e["entity_mapping"]["tier"] for e in entries)
    print("  entity tiers (numeric):", dict(tiers))

    models = Counter(e["row_model"] for e in entries)
    print("  row models (numeric):", dict(models))

    aux_models = Counter(e["row_model"] for e in aux)
    print("  aux models:", dict(aux_models))

    # payload weight per row-model class
    resolved_models = {"fixed_stride", "variable_length_rows_fully_consumed",
                       "template_anchored_variable_rows", "ordinal_keyed_fixed_stride",
                       "empty_table_payload", "12byte_metadata_rows",
                       "length_prefixed_string_pool", "byte_identical_alias_of_table_23.dat",
                       "ordinal_tagged_variable_payload"}
    tot_bytes = sum(e["payload_size"] for e in census["entries"])
    res_bytes = sum(e["payload_size"] for e in census["entries"] if e["row_model"] in resolved_models)
    print(f"\n  payload bytes total (server_db): {tot_bytes:,}")
    print(f"  payload bytes with resolved row model: {res_bytes:,} ({100*res_bytes/tot_bytes:.1f}%)")

    # ---- named L2 business fields from big-table report
    print("\n== db_tables_big named fields ==")
    big_named = {}
    for tname, tdata in big["tables"].items():
        named = None
        if isinstance(tdata, dict):
            for key in ("named_fields", "l2_fields", "fields", "business_fields"):
                if key in tdata:
                    named = tdata[key]
                    break
        if named is None:
            # fall back: dump keys
            print(f"  {tname}: keys={list(tdata.keys()) if isinstance(tdata, dict) else type(tdata).__name__}")
            continue
        big_named[tname] = named
        print(f"  {tname}: {json.dumps(named, ensure_ascii=False)[:300]}")

    # schema field count for mapped big tables
    print("\n== per-table field coverage (mapped tables) ==")
    table_entity = {2: "city.xml#city", 3: "club.xml#club", 21: "stadium.xml#stad",
                    24: "team.xml#team", 25: "comp.xml#comp", 10: "nation.xml#nati",
                    8: "language.xml#lang", 41: "currency.xml#curr", 7: "media source.xml#mdso"}
    for tid, ent in table_entity.items():
        n = entity_fields.get(ent)
        print(f"  table_{tid} -> {ent}: schema fields = {n}")

    tot_schema = sum(entity_fields.get(e, 0) for e in table_entity.values())
    print(f"  sum schema fields over the 9 mapped entities: {tot_schema}")

    # auxiliaries tiers
    aux_tiers = Counter(e["entity_mapping"]["tier"] for e in aux)
    print("\n  aux entity tiers:", dict(aux_tiers))
    return 0


if __name__ == "__main__":
    sys.exit(main())
