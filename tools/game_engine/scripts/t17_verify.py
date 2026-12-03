#!/usr/bin/env python3
"""T17 self-test and artifact builder for FM27 2700_fm DB decoding."""
from __future__ import annotations

import argparse
import json
import sys
import traceback
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "lib"))
from db2700_reader import DB2700Reader, DB2700Error, write_products  # noqa: E402


def selftest() -> int:
    try:
        reader = DB2700Reader()
        schema, samples = reader.analyze(verify_all_fmf_members=True)
        uid_probe = reader.lookup_uid(3, 676, 8)
        if uid_probe["primary_name"] != "Liverpool":
            raise DB2700Error("table/UID direct lookup failed")

        expected_files = {
            "basic_people_db.dat", "client_db.dat", "lang_db.dat",
            "lang_db_general.dat", "non_pl_hist_dt.dat", "non_pl_hist_id.dat",
            "non_pl_hist_index.dat", "people_db.dat", "pl_hist_dt.dat",
            "pl_hist_id.dat", "pl_hist_index.dat", "server_db.dat", "summary.dat",
        }
        if set(schema["files"]) != expected_files:
            raise DB2700Error(f"top-level file set mismatch: {sorted(schema['files'])}")
        if len(schema["files"]["server_db.dat"]["fmf"]["members"]) != 77:
            raise DB2700Error("server_db FMF member count changed")
        if len(schema["files"]["client_db.dat"]["fmf"]["members"]) != 31:
            raise DB2700Error("client_db FMF member count changed")
        if len(schema["files"]["lang_db.dat"]["fmf"]["members"]) != 400:
            raise DB2700Error("lang_db FMF member count changed")

        summary = samples["verification_summary"]
        if summary["all_top_level_dat_files_parsed"] != len(expected_files):
            raise DB2700Error("not all top-level dat files were parsed")
        if not summary["all_fmf_members_decompressed_and_size_checked"]:
            raise DB2700Error("FMF members were not fully verified")
        if summary["lang_table_21_exact_rows"] != 52406:
            raise DB2700Error("stadium language row count mismatch")
        if summary["lang_table_25_exact_rows"] != 8084:
            raise DB2700Error("competition language row count mismatch")
        if summary["lang_table_9_exact_rows"] != 251:
            raise DB2700Error("nation language row count mismatch")
        if summary["lang_table_3_selected_rows"] < 100420:
            raise DB2700Error("too few club name records decoded")

        club_uids = {row["uid"] for row in samples["clubs"]}
        if club_uids != {600, 602, 630, 676, 679, 680, 728}:
            raise DB2700Error(f"club sample UID set mismatch: {sorted(club_uids)}")
        if not any(row["name"] == "Liverpool" and row["uid"] == 676 for row in samples["clubs"]):
            raise DB2700Error("Liverpool cross-file name/UID join missing")
        if not any(row["name"] == "Premier League" and row["uid"] == 11 for row in samples["competitions"]):
            raise DB2700Error("Premier League language/client ordinal join missing")
        if not any(row["name"] == "Anfield" and row["uid"] == 676 for row in samples["stadiums"]):
            raise DB2700Error("Anfield language/server/client ordinal join missing")
        if not any(row["name"] == "England" and row["uid"] == 765 for row in samples["nations"]):
            raise DB2700Error("England language/client UID join missing")
        if samples["people"][0]["people_db_person_uid"] != samples["people"][0]["basic_people_db_uid"]:
            raise DB2700Error("people/basic_people UID join mismatch")
        if len(samples["history"]["player_history"]["detail_unit_hex"]) != 88:
            raise DB2700Error("player history sample is not 44 bytes")
        if len(samples["history"]["non_player_history"]["detail_unit_hex"]) != 48:
            raise DB2700Error("non-player history sample is not 24 bytes")

        out = write_products(schema, samples)
        # Re-open generated JSON to verify encoding and required keys.
        generated_schema = json.loads((out / "db2700_schema_spec.json").read_text(encoding="utf-8"))
        generated_samples = json.loads((out / "db2700_decoded_samples.json").read_text(encoding="utf-8"))
        if generated_schema["schema_version"] != 1 or len(generated_samples["clubs"]) != 7:
            raise DB2700Error("generated artifacts failed JSON round-trip")
        total_members = sum(item["fmf"]["member_count"] for item in schema["files"].values() if "fmf" in item)
        print(f"T17 selftest: PASS; files={len(expected_files)}, FMF_members={total_members}, clubs={len(samples['clubs'])}, output={out}")
        return 0
    except Exception:
        traceback.print_exc()
        print("T17 selftest: FAIL")
        return 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selftest", action="store_true", help="run full offline verification and write deliverables")
    args = parser.parse_args()
    if not args.selftest:
        parser.error("--selftest is required")
    return selftest()


if __name__ == "__main__":
    raise SystemExit(main())
