#!/usr/bin/env python3
"""Build the batch corner-stand test FMF for all stadiums in the user intent list.

Wrapper around scripts/batch_corner_stands.py (unmodified): reuses its lookup
selection, official-shape analysis and lsop=1 record builder, then merges every
stadium's update rows into ONE records JSON, encodes ONE DBC and packs ONE .fmf
together with the original data update.jpg and details.aom taken from the
decrypted 世界0.3.2 archive. Validation (editor_validate v3), binary self-checks
and a per-stadium coverage report are part of the run.

User files are read-only; all outputs stay inside the workspace reports/ tree.
"""
from __future__ import annotations

import copy
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = ROOT / "scripts"
BATCH_DIR = ROOT / "reports" / "editor_gen" / "batch_corner_stands"
INTENT_PATH = BATCH_DIR / "意图清单.json"
STEM = "批量-世界0.3.2-边角看台"
RECORDS_PATH = BATCH_DIR / f"{STEM}.json"
FMF_GENERATED = ROOT / "reports" / "editor_fmf" / "generated" / "batch_corner_stands" / STEM
STAGE_DIR = FMF_GENERATED / "stage"
ENCODED_DIR = FMF_GENERATED / "encoded"
WRITER_FMF = ROOT / "reports" / "editor_fmf" / "generated" / f"{STEM}.fmf"
FINAL_FMF = BATCH_DIR / f"{STEM}.fmf"
DECRYPTED_SOURCE = ROOT / "reports" / "editor_fmf" / "decrypted" / "世界0.3.2" / "世界0.3.2"
SOURCE_FMF_INDEX = ROOT / "reports" / "editor_fmf" / "index.json"
VALIDATION_XML = BATCH_DIR / f"{STEM}-validator_projection.xml"
VALIDATION_JSON = BATCH_DIR / f"{STEM}-v3.json"
ACCEPTANCE_PATH = BATCH_DIR / f"{STEM}-验收报告.json"

if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
if str(ROOT / "tools" / "python") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools" / "python"))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from modding_read_dbdat import lookup as dbdat_lookup  # noqa: E402
from modding_decode_dbc import obtain_payload, parse_payload  # noqa: E402
from modding_editor_fmf_crypto import parse_archive, decrypt_body  # noqa: E402
from modding_encode_dbc import record_tree_equal  # noqa: E402
import batch_corner_stands as bcs  # noqa: E402

USER_TARGET_FIELDS = ("exis", "capc", "seat")
SPOT_CHECK_COUNT = 3


class BuildError(RuntimeError):
    pass


def run_cli(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", check=False)


def slot_summary(slot: dict[str, Any]) -> dict[str, Any]:
    return {key: bcs.safe_old_value(key, slot) for key in bcs.SNAPSHOT_FIELDS}


def main() -> int:
    intent = json.loads(INTENT_PATH.read_text(encoding="utf-8"))
    stadiums = intent["stadiums"]
    print(f"intent: {len(stadiums)} stadiums, {intent['attempt_count']} lsop=0 insert attempts")

    template_path = bcs.TEMPLATE_PATH.resolve(strict=True)
    template = json.loads(template_path.read_text(encoding="utf-8"))
    official_shape, template_rows = bcs.analyze_official_reference(template, template_path)
    missing = set(USER_TARGET_FIELDS) - set(template_rows)
    if missing:
        raise BuildError(f"official reference lacks template rows for {sorted(missing)}")

    # ---- phase 1: lookup every stadium, attach original snapshots, build per-stadium rows
    coverage: list[dict[str, Any]] = []
    stadium_containers: list[dict[str, Any]] = []
    global_ids: set[int] = set()
    spot_pool: list[dict[str, Any]] = []
    total_changes = 0

    for entry in stadiums:
        dbid = entry["DBID"]
        item: dict[str, Any] = {
            "DBID": dbid,
            "db_unique_id": entry["db_unique_id"],
            "attempted_slots": entry["attempted_slots"],
            "attempt_shape": "lsop=0 insert_new_item (editor-rejected, Ssds allow_add=false)",
            "target_values": None,
            "original_slots": None,
            "changed_fields_per_slot": {},
            "generated_update_count": 0,
            "status": None,
            "reason": None,
            "lookup": None,
        }
        try:
            lookup_result = dbdat_lookup(dbid, None)
            hit = bcs.select_stadium_hit(lookup_result, dbid)
        except Exception as exc:
            item["status"] = "SKIPPED"
            item["reason"] = f"{type(exc).__name__}: {exc}"
            coverage.append(item)
            print(f"[skip] DBID {dbid}: {item['reason']}")
            continue

        slots_by_index = {int(slot["indx"]): slot for slot in hit["ssds"]}
        item["lookup"] = {
            "archive": hit.get("archive"), "table_id": hit.get("table_id"),
            "record_index": hit.get("record_index"), "rdui": hit.get("rdui"),
            "db_unique_id": hit.get("candidate_db_unique_id"),
            "server_table_row_offset": hit.get("server_table_row_offset"),
            "coordinates": {k: hit["candidate_schema_fields"][k]
                            for k in ("Slat_f32", "Slon_f32")
                            if k in hit.get("candidate_schema_fields", {})},
        }
        item["original_slots"] = {str(idx): slot_summary(slot) for idx, slot in slots_by_index.items()}

        capc = next((s["target_fields"].get("capc") for s in entry["slot_targets"]
                     if s["target_fields"].get("capc") is not None), None)
        if not isinstance(capc, int) or not 0 <= capc <= 65535:
            item["status"] = "SKIPPED"
            item["reason"] = f"user capc {capc!r} is not a uint16"
            coverage.append(item)
            print(f"[skip] DBID {dbid}: {item['reason']}")
            continue

        updates = {"exis": True, "capc": capc, "seat": True}
        item["target_values"] = {"slots": list(entry["attempted_slots"]), **updates}

        diffs: dict[str, list[str]] = {}
        for idx in entry["attempted_slots"]:
            slot = slots_by_index[idx]
            diffs[str(idx)] = [name for name in USER_TARGET_FIELDS
                               if bcs.safe_old_value(name, slot) != updates[name]]
        item["changed_fields_per_slot"] = diffs

        if all(not changed for changed in diffs.values()):
            item["status"] = "NO-OP"
            item["reason"] = "all attempted slots already match the requested values"
            coverage.append(item)
            print(f"[noop] DBID {dbid}: original values already match targets")
            continue

        request = {
            "dbid": dbid,
            "name": f"DBID-{dbid}",
            "output_stem": STEM,
            "settings": {"slots": list(entry["attempted_slots"])},
            "updates": updates,
        }
        try:
            records_json, audit_rows = bcs.build_records_json(
                template, template_rows, hit, request, lookup_result, RECORDS_PATH, template_path)
        except Exception as exc:
            item["status"] = "SKIPPED"
            item["reason"] = f"record build: {type(exc).__name__}: {exc}"
            coverage.append(item)
            print(f"[skip] DBID {dbid}: {item['reason']}")
            continue

        rows = records_json["db_changes_table"]["records"]
        if len(rows) != len(audit_rows):
            raise BuildError(f"DBID {dbid}: row/audit count mismatch {len(rows)} != {len(audit_rows)}")
        for audit in audit_rows:
            rid = audit["db_random_id"]
            if rid in global_ids:
                raise BuildError(f"duplicate deterministic db_random_id {rid} across stadiums")
            global_ids.add(rid)
        stadium_containers.append({
            "dbid": dbid, "container": records_json,
            "audit_rows": audit_rows, "hit": hit, "request": request,
        })
        item["generated_update_count"] = len(audit_rows)
        item["status"] = "OK"
        total_changes += len(audit_rows)
        coverage.append(item)
        spot_pool.append({"dbid": dbid, "hit": hit, "audit_rows": audit_rows})
        print(f"[ok] DBID {dbid}: slots {entry['attempted_slots']} -> {len(audit_rows)} lsop=1 updates")

    ok_items = [c for c in coverage if c["status"] == "OK"]
    if not ok_items:
        raise BuildError("no stadium produced records; nothing to pack")

    # ---- phase 2: merge into ONE records JSON
    merged_rows: list[dict[str, Any]] = []
    for entry_index, container_info in enumerate(stadium_containers):
        for row in container_info["container"]["db_changes_table"]["records"]:
            row = copy.deepcopy(row)
            row["index"] = len(merged_rows)
            bcs.clear_stale_offsets(row)
            merged_rows.append(row)
    merged: dict[str, Any] = {
        "source_file": RECORDS_PATH.name,
        "payload_size": None,
        "payload_sha256": None,
        "header": copy.deepcopy(template["header"]),
        "root_prefix_indices": copy.deepcopy(template["root_prefix_indices"]),
        "root_properties_before_files": copy.deepcopy(template["root_properties_before_files"]),
        "file_records": copy.deepcopy(template["file_records"]),
        "root_properties_after_files": copy.deepcopy(template["root_properties_after_files"]),
        "db_changes_table": {
            "count_word_offset": template["db_changes_table"].get("count_word_offset"),
            "record_count": len(merged_rows),
            "record_field_count_histogram": {"6": len(merged_rows)},
            "records": merged_rows,
        },
        "parse_validation": {
            "fully_consumed": None,
            "consumed_bytes": None,
            "trailing_bytes": None,
            "file_record_count": len(template["file_records"]),
            "db_record_count_header_equals_table": True,
            "generated_before_encode": True,
        },
        "source": {
            "input_kind": "generated_batch_record_tree_from_official_Ssds_reference",
            "template": str(template_path),
            "original_container": None,
        },
        "provenance": {
            "generator": "reports/editor_gen/batch_corner_stands/build_batch_fmf.py wrapping scripts/batch_corner_stands.py",
            "template_sha256": hashlib.sha256(template_path.read_bytes()).hexdigest(),
            "intent_source": [
                str(ROOT / "reports" / "editor_data" / "世界0.3.2-球场修复.tree.json"),
                str(ROOT / "reports" / "editor_data" / "世界0.3.2.tree.json"),
            ],
            "intent_note": ("User XML contained 128 lsop=0 insert_new_item Ssds attempts across 32 stadiums "
                            "(slots 1/3/5/7; exis=true, capc=per-stadium, seat=true); the editor rejects inserts "
                            "into allow_add=false lists, so every attempt is mapped to lsop=1 single-field updates "
                            "of the existing table_21 slots using the user's own values. Original roof/iuse/cond/sage "
                            "and untouched slots keep their lookup values."),
            "stadium_count": len(stadium_containers),
            "db_change_count": len(merged_rows),
            "stadiums": [{
                "dbid": c["dbid"],
                "db_unique_id": int(c["hit"]["candidate_db_unique_id"]),
                "record_index": c["hit"].get("record_index"),
                "slots": c["request"]["settings"]["slots"],
                "updates": c["request"]["updates"],
                "update_count": len(c["audit_rows"]),
            } for c in stadium_containers],
            "encoding_note": ("Per-field lsop=1 updates; every olvl is copied from the table_21 lookup snapshot "
                              "before any generated update is applied."),
        },
    }
    merged["header"]["announced_db_change_count"] = len(merged_rows)
    RECORDS_PATH.write_text(json.dumps(merged, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"[merge] {len(merged_rows)} db_change records from {len(stadium_containers)} stadiums -> {RECORDS_PATH.name}")

    # ---- phase 3: encode ONE DBC
    ENCODED_DIR.mkdir(parents=True, exist_ok=True)
    encoder_proc = run_cli([sys.executable, "-I", str(SCRIPTS / "modding_encode_dbc.py"),
                            str(RECORDS_PATH), "--output-dir", str(ENCODED_DIR)])
    dbc_path = ENCODED_DIR / f"{RECORDS_PATH.stem}.dbc"
    if encoder_proc.returncode != 0 or not dbc_path.exists():
        raise BuildError(f"DBC encoder failed:\n{encoder_proc.stdout}\n{encoder_proc.stderr}")
    print(f"[encode] {dbc_path}")

    payload, source_meta = obtain_payload(dbc_path)
    decoded, reader = parse_payload(payload, dbc_path.name)
    if reader.pos != len(payload) or not record_tree_equal(merged, decoded):
        raise BuildError("generated DBC did not decode to its input record tree")
    if len(decoded["db_changes_table"]["records"]) != len(merged_rows):
        raise BuildError("decoded record count differs from generated count")

    # ---- phase 4: pack ONE .fmf with original jpg/aom companions
    if STAGE_DIR.exists():
        shutil.rmtree(STAGE_DIR)
    STAGE_DIR.mkdir(parents=True)
    shutil.copy2(dbc_path, STAGE_DIR / dbc_path.name)
    jpg_source = DECRYPTED_SOURCE / "data update.jpg"
    aom_source = DECRYPTED_SOURCE / "_data" / "details.aom"
    if not jpg_source.exists() or not aom_source.exists():
        raise BuildError(f"original companions missing under {DECRYPTED_SOURCE}")
    shutil.copy2(jpg_source, STAGE_DIR / "data update.jpg")
    (STAGE_DIR / "_data").mkdir()
    shutil.copy2(aom_source, STAGE_DIR / "_data" / "details.aom")

    # preserve the original directory time fields for jpg/aom via a custom source index
    source_index = json.loads(SOURCE_FMF_INDEX.read_text(encoding="utf-8"))
    original_entry = next(a for a in source_index
                          if Path(a.get("file", "")).name == "世界0.3.2.fmf")
    times_by_path = {e["path"]: e["time_fields"] for e in original_entry["entries"]}
    custom_index = [{
        "file": str(WRITER_FMF),
        "entries": [
            {"path": f"{STEM}/data update.jpg", "time_fields": times_by_path["世界0.3.2/data update.jpg"]},
            {"path": f"{STEM}/_data/details.aom", "time_fields": times_by_path["世界0.3.2/_data/details.aom"]},
        ],
    }]
    custom_index_path = FMF_GENERATED / "source_times_index.json"
    custom_index_path.write_text(json.dumps(custom_index, ensure_ascii=False, indent=1), encoding="utf-8")

    writer_proc = run_cli([sys.executable, "-I", str(SCRIPTS / "modding_editor_fmf_write.py"),
                           "--input-dir", str(STAGE_DIR), "--output", str(WRITER_FMF),
                           "--root-name", STEM,
                           "--source-index", str(custom_index_path),
                           "--source-archive-stem", STEM])
    if writer_proc.returncode != 0 or not WRITER_FMF.exists():
        raise BuildError(f"AFE writer failed:\n{writer_proc.stdout}\n{writer_proc.stderr}")
    print(f"[pack] {WRITER_FMF}")

    # ---- phase 5: binary self-check on the final FMF
    archive = parse_archive(WRITER_FMF)
    if archive["entry_count"] != 3:
        raise BuildError(f"expected 3 FMF members (dbc+jpg+aom), got {archive['entry_count']}")
    member_check = {"dbc": None, "jpg": None, "aom": None}
    for member, envelope, body in archive["entries"]:
        decrypted = decrypt_body(envelope, body)
        if member["path"] == f"{STEM}/{STEM}.dbc":
            if decrypted != dbc_path.read_bytes():
                raise BuildError("packed DBC member is not byte-identical to the encoded DBC")
            member_check["dbc"] = "byte-identical to encoded DBC"
            check_payload, _ = obtain_payload_from_bytes(decrypted)
            final_decoded, final_reader = parse_payload(check_payload, member["path"])
            if final_reader.pos != len(check_payload):
                raise BuildError("decoded payload not fully consumed")
            if not record_tree_equal(merged, final_decoded):
                raise BuildError("record tree decoded from FMF DBC member differs from generated JSON")
            record_count = len(final_decoded["db_changes_table"]["records"])
            if record_count != len(merged_rows):
                raise BuildError(f"FMF decoded record count {record_count} != generated {len(merged_rows)}")
            member_check["decoded_record_count"] = record_count
        elif member["path"] == f"{STEM}/data update.jpg":
            if decrypted != jpg_source.read_bytes():
                raise BuildError("jpg member differs from original data update.jpg")
            member_check["jpg"] = "byte-identical to original"
        elif member["path"] == f"{STEM}/_data/details.aom":
            if decrypted != aom_source.read_bytes():
                raise BuildError("aom member differs from original details.aom")
            member_check["aom"] = "byte-identical to original"
    if member_check["dbc"] is None or member_check["jpg"] is None or member_check["aom"] is None:
        raise BuildError(f"FMF member set mismatch: {[m['path'] for m, _, _ in archive['entries']]}")
    print(f"[self-check] members: {member_check}")

    # ---- phase 6: official shape audit + editor_validate v3 (must be 0 ERROR)
    shape = bcs.shape_histograms(final_decoded)
    expected_outer = {"/".join(bcs.EXPECTED_OUTER_CODES): len(merged_rows)}
    expected_new = {"/".join(bcs.EXPECTED_NEW_VALUE_CODES): len(merged_rows)}
    expected_olvl = {"/".join(bcs.EXPECTED_OLVL_CODES): len(merged_rows)}
    shape_matches = (shape["outer_field_sequence_histogram"] == expected_outer
                     and shape["new_value_field_sequence_histogram"] == expected_new
                     and shape["olvl_field_sequence_histogram"] == expected_olvl
                     and shape["olvl_field_count_histogram"] == {"12": len(merged_rows)})
    if not shape_matches:
        raise BuildError(f"batch Ssds shape diverged from official reference: {shape}")

    bcs.write_audit_xml(final_decoded, VALIDATION_XML)
    validator_proc = run_cli([sys.executable, "-I", str(SCRIPTS / "editor_validate.py"),
                              str(VALIDATION_XML), "--output", str(VALIDATION_JSON)])
    if not VALIDATION_JSON.exists():
        raise BuildError(f"validator wrote no report:\n{validator_proc.stdout}\n{validator_proc.stderr}")
    validation = json.loads(VALIDATION_JSON.read_text(encoding="utf-8"))
    errors = validation.get("summary", {}).get("errors")
    op_hist = validation.get("db_changes_audit", {}).get("op_class_histogram", {})
    if validation.get("validator_version") != 3 or errors != 0:
        raise BuildError(f"editor_validate v3 reported errors={errors}, issues={validation.get('issues')}")
    if op_hist.get("update_item_field") != len(merged_rows):
        raise BuildError(f"v3 op histogram not all update_item_field: {op_hist}")
    print(f"[v3] status={validation['status']} errors=0 warnings={validation['summary'].get('warnings')} "
          f"op={op_hist}")

    # ---- phase 7: spot-check 3 stadiums' olvl against a fresh lookup
    preferred = [23318212]
    picked = preferred + [d for d in [s["dbid"] for s in spot_pool] if d not in preferred]
    picked = picked[:SPOT_CHECK_COUNT] if len(picked) >= SPOT_CHECK_COUNT else picked
    spot_results = []
    for dbid in picked:
        info = next(s for s in spot_pool if s["dbid"] == dbid)
        fresh = dbdat_lookup(dbid, None)
        fresh_hit = bcs.select_stadium_hit(fresh, dbid)
        fresh_slots = {int(s["indx"]): s for s in fresh_hit["ssds"]}
        mismatch = None
        for audit in info["audit_rows"]:
            snapshot = {key: bcs.safe_old_value(key, fresh_slots[audit["indx"]])
                        for key in bcs.SNAPSHOT_FIELDS}
            if audit["olvl"] != snapshot:
                mismatch = {"indx": audit["indx"], "audit_olvl": audit["olvl"], "fresh": snapshot}
                break
        spot_results.append({
            "dbid": dbid, "rows_checked": len(info["audit_rows"]),
            "olvl_matches_fresh_lookup": mismatch is None, "mismatch": mismatch,
        })
        print(f"[spot] DBID {dbid}: {len(info['audit_rows'])} rows, "
              f"olvl==fresh_lookup: {mismatch is None}")
    if any(not s["olvl_matches_fresh_lookup"] for s in spot_results):
        raise BuildError("spot-check found olvl differing from fresh lookup")

    # ---- phase 8: ship the final FMF into the batch directory + acceptance report
    shutil.copy2(WRITER_FMF, FINAL_FMF)
    writer_manifest_path = Path(str(WRITER_FMF) + ".verification.json")
    writer_manifest = json.loads(writer_manifest_path.read_text(encoding="utf-8")) if writer_manifest_path.exists() else {}
    verification_copy = BATCH_DIR / f"{STEM}.fmf.verification.json"
    if writer_manifest:
        verification_copy.write_text(json.dumps(writer_manifest, ensure_ascii=False, indent=2) + "\n",
                                     encoding="utf-8")

    skipped = [c for c in coverage if c["status"] == "SKIPPED"]
    noop = [c for c in coverage if c["status"] == "NO-OP"]
    acceptance = {
        "product": {
            "fmf": str(FINAL_FMF),
            "fmf_sha256": hashlib.sha256(FINAL_FMF.read_bytes()).hexdigest(),
            "fmf_size": FINAL_FMF.stat().st_size,
            "writer_copy": str(WRITER_FMF),
            "writer_verification": str(verification_copy),
            "records_json": str(RECORDS_PATH),
            "dbc": str(dbc_path),
            "dbc_sha256": hashlib.sha256(dbc_path.read_bytes()).hexdigest(),
            "members": [{"path": m["path"], "size": m["size"]} for m, _, _ in archive["entries"]],
        },
        "intent_summary": {
            "source": intent["sources"]["世界0.3.2-球场修复(用户)"],
            "attempt_shape": "lsop=0 insert_new_item into Ssds (allow_add=false) -> editor-rejected",
            "stadium_count": intent["stadium_count"],
            "attempt_count": intent["attempt_count"],
            "mapping": "lsop=1 single-field updates of existing table_21 slots with user's exis/capc/seat values",
            "user_fields": list(USER_TARGET_FIELDS),
            "unmapped_user_fields": {},
            "fields_left_at_original": ["roof", "iuse", "cond", "sage", "rofs", "tunn", "tclo", "reno",
                                        "slots other than the attempted ones"],
        },
        "totals": {
            "stadiums_in_intent": len(coverage),
            "stadiums_generated": len(ok_items),
            "stadiums_noop": len(noop),
            "stadiums_skipped": len(skipped),
            "db_change_records": len(merged_rows),
        },
        "coverage": coverage,
        "validation": {
            "validator": "scripts/editor_validate.py v3",
            "projection_xml": str(VALIDATION_XML),
            "report": str(VALIDATION_JSON),
            "status": validation["status"],
            "errors": errors,
            "warnings": validation["summary"].get("warnings"),
            "op_class_histogram": op_hist,
            "known_warnings": ["Ssds debug_only=true (editor may require Debug mode to edit this property)"],
        },
        "self_checks": {
            "record_tree_equal_after_encode": True,
            "fmf_member_count": archive["entry_count"],
            "fmf_members": member_check,
            "fmf_decoded_record_count": member_check.get("decoded_record_count"),
            "fmf_decoded_record_count_matches_generated": member_check.get("decoded_record_count") == len(merged_rows),
            "official_shape_matches": shape_matches,
            "shape_histograms": shape,
            "all_updates_lsop1": True,
            "db_random_id_globally_unique": True,
            "spot_checks": spot_results,
            "editor_or_game_load_tested": False,
        },
        "official_reference": official_shape,
    }
    ACCEPTANCE_PATH.write_text(json.dumps(acceptance, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # intent list v2: attach original snapshots + mapping outcome per stadium
    by_dbid = {c["DBID"]: c for c in coverage}
    intent["mapping"] = {
        "rule": "lsop=0 insert attempt -> lsop=1 single-field updates of existing slots (capc/exis/seat from user attempts)",
        "user_fields": list(USER_TARGET_FIELDS),
        "outcome_summary": acceptance["totals"],
    }
    for st in intent["stadiums"]:
        c = by_dbid.get(st["DBID"])
        if c:
            st["original_slots"] = c["original_slots"]
            st["target_values"] = c["target_values"]
            st["changed_fields_per_slot"] = c["changed_fields_per_slot"]
            st["status"] = c["status"]
            st["reason"] = c["reason"]
            st["generated_update_count"] = c["generated_update_count"]
            st["lookup"] = c["lookup"]
    INTENT_PATH.write_text(json.dumps(intent, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print("\n==== coverage ====")
    for c in coverage:
        fields = c["generated_update_count"]
        print(f"DBID {c['DBID']}: slots={c['attempted_slots']} fields={fields} status={c['status']}"
              + (f" ({c['reason']})" if c["reason"] else ""))
    print(f"\nWROTE {FINAL_FMF}")
    print(f"WROTE {ACCEPTANCE_PATH}")
    print(f"TOTAL stadiums={len(coverage)} generated={len(ok_items)} noop={len(noop)} "
          f"skipped={len(skipped)} db_changes={len(merged_rows)}")
    return 0


def obtain_payload_from_bytes(data: bytes) -> tuple[bytes, dict[str, Any]]:
    """Decode payload from an already-decrypted DBC byte string via a temp file-free path."""
    import io
    from modding_decode_dbc import obtain_payload as _obtain
    # obtain_payload expects a path; reuse it on an in-memory temp under the workspace reports tree
    tmp = ENCODED_DIR / "_verify_tmp.dbc"
    tmp.write_bytes(data)
    try:
        return _obtain(tmp)
    finally:
        tmp.unlink(missing_ok=True)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (BuildError, OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(f"[fail] {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(1)
