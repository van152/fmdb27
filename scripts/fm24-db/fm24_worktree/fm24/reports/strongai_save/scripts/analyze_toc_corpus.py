from __future__ import annotations
import collections
import json
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[1]
TOC_DIR = ROOT / "inputs" / "ida_reference"
OUT = ROOT / "reports" / "toc_corpus_summary.json"
KEY_MEMBERS = {
    "game_db.dat", "game_info.dat", "memory_pools.dat", "save_game_summary.dat",
    "person_db_changes.cmt", "humans.dat", "pl_hist_dt.dat", "pl_hist_id.dat",
    "pl_hist_index.dat", "non_pl_hist_dt.dat", "non_pl_hist_id.dat",
    "non_pl_hist_index.dat",
}

def main() -> int:
    docs = []
    for path in sorted(TOC_DIR.glob("*.toc.json")):
        doc = json.loads(path.read_text(encoding="utf-8-sig"))
        entries = doc.get("toc_entries", [])
        validation = doc.get("full_member_validation", {})
        validated = {x.get("path"): x for x in validation.get("members", [])}
        paths = {x.get("path") for x in entries}
        ext = collections.Counter(Path(x.get("path", "")).suffix.lower() for x in entries)
        packed = sum(int(x.get("packed_size", 0)) for x in entries)
        decoded = sum(int(x.get("size", 0)) for x in entries)
        ordered = sorted(entries, key=lambda x: int(x.get("offset", 0)))
        cursor = 0
        gaps = []
        overlaps = []
        for e in ordered:
            start = int(e.get("offset", 0))
            end = start + int(e.get("packed_size", 0))
            if start > cursor:
                gaps.append({"start": cursor, "end": start, "size": start - cursor})
            elif start < cursor:
                overlaps.append({"start": start, "end": min(cursor, end)})
            cursor = max(cursor, end)
        expected_end = int(doc.get("toc_offset_absolute", 0)) - int(doc.get("data_base_absolute", 0))
        time_fields = collections.Counter(tuple(e.get("time_fields", [])) for e in entries)
        frame_shapes = collections.Counter((
            v.get("frame_content_size"), v.get("window_size"), v.get("dict_id"),
            v.get("has_checksum"), v.get("header_size")
        ) for v in validated.values())
        layout_validation = {
            "first_member_offset": int(ordered[0].get("offset", 0)) if ordered else None,
            "last_member_end": cursor,
            "expected_data_region_end": expected_end,
            "packed_size_sum": packed,
            "gap_count": len(gaps), "overlap_count": len(overlaps),
            "gaps": gaps[:20], "overlaps": overlaps[:20],
            "contiguous_data_region": bool(ordered) and not gaps and not overlaps and cursor == expected_end and packed == expected_end,
            "time_field_variants": len(time_fields),
            "time_field_examples": [{"value": list(k), "count": v} for k, v in time_fields.most_common(10)],
            "zstd_frame_shape_variants": len(frame_shapes),
            "zstd_frame_shapes": [{"shape": list(k), "count": v} for k, v in frame_shapes.items()],
        }
        selected = []
        for e in entries:
            if Path(e.get("path", "")).name in KEY_MEMBERS:
                v = validated.get(e.get("path"), {})
                selected.append({
                    "path": e.get("path"), "offset": e.get("offset"),
                    "packed_size": e.get("packed_size"), "size": e.get("size"),
                    "time_fields": e.get("time_fields"),
                    "decoded_sha256": v.get("decoded_sha256"),
                    "has_checksum": v.get("has_checksum"),
                    "window_size": v.get("window_size"),
                })
        docs.append({
            "file": path.name, "sample": doc.get("source_sample"),
            "file_size": doc.get("file_size"), "sha256": doc.get("sha256"),
            "data_base": doc.get("data_base_absolute"),
            "toc_offset": doc.get("toc_offset_absolute"),
            "header_byte_at_25": doc.get("header_byte_at_25"),
            "header_byte_at_25_semantics": doc.get("header_byte_at_25_semantics"),
            "toc_prefix_9_bytes": doc.get("toc_prefix_9_bytes"),
            "directory_payload_size": doc.get("directory_payload_size"),
            "entry_count": len(entries),
            "validated_member_count": validation.get("decompressed_member_count"),
            "checksum_count": validation.get("frame_checksum_count"),
            "decoded_total": validation.get("total_decoded_bytes"),
            "packed_member_total": packed,
            "directory_extensions": dict(ext),
            "layout_validation": layout_validation,
            "paths": sorted(paths), "selected_members": selected,
        })

    pairwise = []
    for i, a in enumerate(docs):
        for b in docs[i + 1:]:
            pa, pb = set(a["paths"]), set(b["paths"])
            pairwise.append({
                "a": a["file"], "b": b["file"],
                "shared_paths": len(pa & pb), "only_a": len(pa - pb), "only_b": len(pb - pa),
                "only_a_examples": sorted(pa - pb)[:30],
                "only_b_examples": sorted(pb - pa)[:30],
            })
    result = {
        "samples": [{k: v for k, v in d.items() if k != "paths"} for d in docs],
        "pairwise_path_diffs": pairwise,
        "aggregate": {
            "sample_count": len(docs),
            "member_count": sum(int(d["entry_count"] or 0) for d in docs),
            "fully_decompressed_members": sum(int(d["validated_member_count"] or 0) for d in docs),
            "frame_checksums": sum(int(d["checksum_count"] or 0) for d in docs),
            "decoded_bytes": sum(int(d["decoded_total"] or 0) for d in docs),
        },
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result["aggregate"], indent=2))
    for d in docs:
        lv = d["layout_validation"]
        print(f"{d['file']}: entries={d['entry_count']} validated={d['validated_member_count']} checksums={d['checksum_count']} decoded={d['decoded_total']} packed={d['packed_member_total']} contiguous={lv['contiguous_data_region']} gaps={lv['gap_count']} overlaps={lv['overlap_count']} header25={d['header_byte_at_25']}")
        for m in d["selected_members"]:
            print(f"  {Path(m['path']).name}: off={m['offset']} packed={m['packed_size']} size={m['size']} checksum={m['has_checksum']} sha={m['decoded_sha256']}")
    print("pairwise:")
    for d in pairwise:
        print(f"  {d['a']} <> {d['b']}: shared={d['shared_paths']} only_a={d['only_a']} only_b={d['only_b']}")
    print("report:", OUT)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())