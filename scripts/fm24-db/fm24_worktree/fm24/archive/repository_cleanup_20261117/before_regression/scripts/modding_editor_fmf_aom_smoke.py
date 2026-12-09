#!/usr/bin/env python3
"""Rebuild and self-verify the minimal XML -> DBC -> generated AOM -> FMF smoke case.

All outputs stay within reports/editor_fmf/ (generated/, decrypted/, and index.json).
This intentionally supports only the empty <list id="files"/> XML skeleton;
it is not a general XML-to-DBC encoder.
"""
from __future__ import annotations

import json
import shutil
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
WORK = ROOT / "reports" / "editor_fmf" / "generated" / "aom_from_zero"
INPUT = WORK / "input"
ROOT_NAME = "AOM-from-zero"
ARCHIVE = ROOT / "reports" / "editor_fmf" / "generated" / "aom-from-zero.fmf"
DECRYPTED = ROOT / "reports" / "editor_fmf" / "decrypted" / ROOT_NAME / ROOT_NAME
DECODED = WORK / "decoded_from_fmf"

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(ROOT / "tools" / "python"))
sys.path.insert(0, str(SCRIPTS))
import zstandard as zstd
from PIL import Image


def run(args: list[str]) -> None:
    result = subprocess.run(args, cwd=ROOT, text=True, encoding="utf-8", errors="replace")
    if result.returncode:
        raise SystemExit(result.returncode)


def main() -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    INPUT.mkdir(parents=True, exist_ok=True)
    source_xml = WORK / "source.xml"
    source_xml.write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<record><list id="files" /></record>\n', encoding="utf-8")
    root = ET.parse(source_xml).getroot()
    if not (root.tag == "record" and len(root) == 1 and root[0].tag == "list"
            and root[0].get("id") == "files" and len(root[0]) == 0):
        raise ValueError("smoke XML is not the supported empty files-list shape")

    # Narrow observed mapping: XML list[files] -> DBC root field `self`.
    payload = (
        struct.pack("<I", 0) + b"chcd\x01\x18" + struct.pack("<II", 0, 0)
        + b"self\x01\x0b" + struct.pack("<I", 0) + struct.pack("<I", 0)
    )
    frame = zstd.ZstdCompressor(level=3, write_content_size=False, write_checksum=True).compress(payload)
    (INPUT / "seed.dbc").write_bytes(b"\x03\x01cbd.\x06\x00\x00" + frame)
    Image.new("RGB", (16, 16), (42, 97, 176)).save(INPUT / "data update.jpg", "JPEG", quality=85)
    if (INPUT / "_data" / "details.aom").exists():
        raise ValueError("smoke input unexpectedly contains a copied AOM")

    run([
        sys.executable, "-I", str(SCRIPTS / "modding_editor_fmf_write.py"),
        "--input-dir", str(INPUT), "--output", str(ARCHIVE),
        "--root-name", ROOT_NAME, "--generate-aom",
    ])
    manifest = json.loads(ARCHIVE.with_suffix(ARCHIVE.suffix + ".verification.json").read_text(encoding="utf-8"))
    verify = manifest["verification"]
    if verify["reader_entry_count"] != 3 or not verify["byte_exact_member_content"]:
        raise ValueError("writer did not verify exactly three byte-identical members")
    if verify["aom_documents_semantically_parsed"] != 1:
        raise ValueError("generated AOM was not semantically parsed")
    if verify["aom_documents"][0]["display_name"] != ROOT_NAME:
        raise ValueError("AOM display name differs from archive root")

    run([sys.executable, "-I", str(SCRIPTS / "modding_editor_fmf_crypto.py"), str(ARCHIVE), "--extract"])
    aom_path = DECRYPTED / "_data" / "details.aom"
    from modding_editor_fmf_write import parse_aom
    aom = parse_aom(aom_path.read_bytes())
    if aom["display_name"] != ROOT_NAME:
        raise ValueError("decrypted AOM display name mismatch")
    with Image.open(DECRYPTED / "data update.jpg") as image:
        image.load()

    if DECODED.exists():
        shutil.rmtree(DECODED)
    run([
        sys.executable, "-I", str(SCRIPTS / "modding_decode_dbc.py"),
        str(DECRYPTED / "seed.dbc"), "--output-dir", str(DECODED),
    ])
    index = json.loads((DECODED / "index.json").read_text(encoding="utf-8"))
    decoded_row = next((item for item in index
                        if Path(item.get("file", "")).name == "seed.dbc"
                        and "decoded_from_fmf" in item.get("output", "")), None)
    if (decoded_row is None or decoded_row.get("status") != "decoded"
            or not decoded_row.get("fully_consumed") or decoded_row.get("db_change_count") != 0):
        raise ValueError("decrypted seed.dbc did not decode completely")
    print(json.dumps({
        "source_xml": str(source_xml), "dbc_payload_bytes": len(payload),
        "archive": str(ARCHIVE), "archive_bytes": manifest["archive_size"],
        "members": verify["reader_entry_count"], "byte_exact": verify["byte_exact_member_content"],
        "aom": {"display_name": aom["display_name"], "author": aom["author_label"],
                "profile_id_candidate": f"0x{aom['profile_id_candidate']:08x}", "bytes": aom["size"]},
        "dbc_fully_consumed": decoded_row["fully_consumed"],
        "official_editor_load_tested": False,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
