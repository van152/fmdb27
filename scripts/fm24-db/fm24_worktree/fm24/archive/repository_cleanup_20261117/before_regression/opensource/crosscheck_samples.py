#!/usr/bin/env python3
"""Cross-check the shipped synthetic samples against the full research toolchain.

This is a MAINTAINER-SIDE validation script (lives outside repo/, references the
research workspace). It proves that the synthetic sample pair produced by
repo/format-samples/generate_samples.py is readable by the full-strength
workspace readers/writers:

  1. modding_decode_dbc.obtain_payload + parse_payload  -> full consumption
  2. modding_encode_dbc.encode_payload on the parsed tree -> byte-identical payload
  3. modding_editor_fmf_crypto.parse_archive + decrypt_body -> member byte-exact

Results are merged into repo/format-samples/verification.json under
"cross_check_workspace_toolchain".
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

WORKSPACE = Path(r"D:\tmp\fm24")
REPO = WORKSPACE / "opensource" / "repo"
SAMPLES = REPO / "format-samples"

sys.path.insert(0, str(WORKSPACE / "tools" / "python"))
sys.path.insert(0, str(WORKSPACE / "scripts"))

from modding_decode_dbc import obtain_payload, parse_payload          # noqa: E402
from modding_encode_dbc import encode_payload                          # noqa: E402
from modding_editor_fmf_crypto import decrypt_body, parse_archive      # noqa: E402


def main() -> None:
    dbc_path = SAMPLES / "sample_editor_data.dbc"
    fmf_path = SAMPLES / "sample_editor_data.fmf"

    results: dict[str, object] = {}
    rows: list[dict] = []

    # 1-2. DBC container: full decode + byte-exact re-encode
    payload, meta = obtain_payload(dbc_path)
    decoded, reader = parse_payload(payload, dbc_path.name)
    reencoded = encode_payload(decoded)
    rows.append({
        "step": "workspace_decode_dbc",
        "tool": "scripts/modding_decode_dbc.py (obtain_payload + parse_payload)",
        "passed": bool(decoded["parse_validation"]["fully_consumed"]),
        "payload_size": meta["payload_size"],
        "payload_sha256": meta["payload_sha256"],
        "db_change_count": decoded["db_changes_table"]["record_count"],
        "file_record_count": len(decoded["file_records"]),
        "fully_consumed": decoded["parse_validation"]["fully_consumed"],
    })
    rows.append({
        "step": "workspace_encode_dbc",
        "tool": "scripts/modding_encode_dbc.py (encode_payload)",
        "passed": reencoded == payload,
        "reencoded_size": len(reencoded),
        "byte_identical_to_sample_payload": reencoded == payload,
    })

    # 3. AFE archive: parse + decrypt + compare against the shipped .dbc bytes
    dbc_bytes = dbc_path.read_bytes()
    parsed = parse_archive(fmf_path)
    member_rows = []
    members_ok = True
    for record, envelope, body in parsed["entries"]:
        plaintext = decrypt_body(envelope, body)
        member_ok = plaintext == dbc_bytes
        members_ok = members_ok and member_ok
        member_rows.append({
            "path": record["path"],
            "size": len(plaintext),
            "sha256": hashlib.sha256(plaintext).hexdigest(),
            "byte_identical_to_sample_dbc": member_ok,
        })
    rows.append({
        "step": "workspace_editor_fmf_crypto",
        "tool": "scripts/modding_editor_fmf_crypto.py (parse_archive + decrypt_body)",
        "passed": members_ok and parsed["entry_count"] == 1,
        "entry_count": parsed["entry_count"],
        "data_base": parsed["data_base"],
        "toc_offset": parsed["toc_offset"],
        "members": member_rows,
    })

    results["description"] = (
        "Cross-check of the shipped synthetic samples against the full research "
        "toolchain (maintainer-side; the workspace toolchain itself is not part "
        "of this repository).")
    results["all_passed"] = all(row["passed"] for row in rows)
    results["steps"] = rows
    results["workspace_reader_version_note"] = (
        "readers located in the maintainer research workspace; they implement "
        "the same documented format as docs/AFE_FORMAT.md and docs/DBC_FORMAT.md")

    verification_path = SAMPLES / "verification.json"
    verification = json.loads(verification_path.read_text(encoding="utf-8"))
    verification["cross_check_workspace_toolchain"] = results
    verification_path.write_text(json.dumps(verification, ensure_ascii=False, indent=2),
                                 encoding="utf-8")
    print(json.dumps({"all_passed": results["all_passed"],
                      "steps": [r["step"] for r in rows],
                      "verification": str(verification_path)},
                     ensure_ascii=False, indent=2))
    if not results["all_passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
