from __future__ import annotations
import collections
import json
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "reports" / "cmt_decoded.jsonl"
OUT = ROOT / "reports" / "cmt_semantics.json"

def main():
    by_id = collections.defaultdict(dict)
    property_counts = collections.Counter()
    version_by_property = collections.defaultdict(collections.Counter)
    value_examples = collections.defaultdict(list)
    for line in SRC.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        f = r["logical_fields"]
        duni = f.get("duni", {}).get("value")
        prop = r.get("property_fourcc_candidate") or str(f.get("prty", {}).get("value"))
        nwvl = f.get("nwvl", {})
        version = f.get("vers", {}).get("value")
        property_counts[prop] += 1
        version_by_property[prop][str(version)] += 1
        if duni is not None:
            by_id[duni][prop] = nwvl
        if len(value_examples[prop]) < 12:
            value_examples[prop].append({"duni": duni, "value": nwvl, "version": version,
                                         "record_index": r["index"]})
    field_sets = collections.Counter("/".join(sorted(props)) for props in (v.keys() for v in by_id.values()))
    per_id_counts = collections.Counter(len(v) for v in by_id.values())
    ids_with_name_pair = sum(1 for v in by_id.values() if "Pfna" in v and "Psna" in v)
    ids_with_common = sum(1 for v in by_id.values() if "Pcna" in v)
    ids_with_full = sum(1 for v in by_id.values() if "Pfln" in v)
    ids_with_delete = sum(1 for v in by_id.values() if "DELE" in v)
    records = []
    for duni, props in sorted(by_id.items()):
        def val(k):
            n = props.get(k)
            if not n:
                return None
            return n.get("value", n.get("raw_hex"))
        records.append({
            "duni": duni, "property_codes": sorted(props),
            "first_name": val("Pfna"), "second_name": val("Psna"),
            "common_name": val("Pcna"), "full_name": val("Pfln"),
            "deleted_marker": val("DELE"),
        })
    summary = {
        "records": sum(property_counts.values()),
        "unique_duni": len(by_id),
        "property_counts": dict(property_counts),
        "version_counts_by_property": {k: dict(v) for k, v in version_by_property.items()},
        "records_per_duni_histogram": dict(per_id_counts),
        "property_set_histogram": dict(field_sets),
        "ids_with_first_and_second_name": ids_with_name_pair,
        "ids_with_common_name": ids_with_common,
        "ids_with_full_name": ids_with_full,
        "ids_with_delete_marker": ids_with_delete,
        "value_examples": dict(value_examples),
        "people_samples": records[:40],
        "interpretation_limits": [
            "DUNI grouping is observed from repeated record IDs; property grouping is not proof of application order.",
            "DELE, UpAC and vers semantics remain unconfirmed without fm.exe consumer code.",
            "Identical CMT hash across four saves suggests a shared version-level baseline/overlay, not per-save edits; more samples or controlled edits are needed.",
        ],
    }
    OUT.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: summary[k] for k in (
        "records", "unique_duni", "property_counts", "records_per_duni_histogram",
        "ids_with_first_and_second_name", "ids_with_common_name", "ids_with_full_name",
        "ids_with_delete_marker", "version_counts_by_property")}, ensure_ascii=False, indent=2))
    print("report:", OUT)

if __name__ == "__main__":
    main()