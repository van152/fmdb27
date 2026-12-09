#!/usr/bin/env python3
"""b61 — minimal container/frame "repair" prototype for the in-house FMF writer.

Purpose: prove that the frame-profile deviations documented in
``reports/b61_save_hook/FMF_CONTAINER_INCOMPATIBILITY.md`` are fixable purely by
writer parameters, without touching the shared modules.

It performs exactly the three fixes that were measured as deviations:

  1. directory `fmf.` frame  : window_log 20, checksum ON, content_size OFF
  2. `.dbc` member frame     : window_log 22, checksum ON, content_size OFF
  3. directory entry order   : official order (`<stem>.dbc`, `data update.jpg`,
                               `_data/details.aom`) instead of `sorted()`

It does NOT touch AES key/IV randomness (legitimate), does NOT add a missing
`data update.jpg` member (that is a content issue, reported but not invented
here), and does NOT modify anything in the main tree.

Every output goes to this task's scratch directory and an existing file is never
overwritten without `--allow-overwrite`.

**This is a writer-parameter prototype, not a delivery.** A repaired file that
conforms to the measured official profile is still unverified until the official
Editor accepts it; that check needs the GUI and belongs to b56/Terra.

Usage
-----
    py -V:3.12 -I scripts/b61_container_repair.py --help
    py -V:3.12 -I scripts/b61_container_repair.py repair --input A.fmf
    py -V:3.12 -I scripts/b61_container_repair.py selftest

Exit codes: 0 = repaired and conforms, 1 = repaired but still deviating / check
failed, 2 = usage / fatal.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import io
import json
import os
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS_PYTHON = Path(r"<work-root>/tools/python")
OUT_DIR = ROOT / "scratch" / "b61_save_hook" / "repair"
REPORT_DIR = ROOT / "reports" / "b61_save_hook" / "repair"

AFE_MAGIC = bytes.fromhex("02016166652e080000")
DIRECTORY_MAGIC = bytes.fromhex("0201666d662e080000")
ZSTD_MAGIC = b"\x28\xb5\x2f\xfd"

OFFICIAL_DIR_PROFILE = {"window_log": 20, "level": 2,
                        "checksum": 1, "content_size": 0, "chunk": 16384}
OFFICIAL_DBC_PROFILE = {"window_log": 22, "level": 10,
                        "checksum": 1, "content_size": 0, "chunk": 16384}

# Official directory order, as observed in 18/18 user archives.
OFFICIAL_ORDER = ["<stem>.dbc", "data update.jpg", "details.aom"]


def _bootstrap() -> None:
    scripts = str(Path(__file__).resolve().parent)
    for p in (str(TOOLS_PYTHON), scripts, str(ROOT / "scripts")):
        if p not in sys.path:
            sys.path.insert(0, p)


def now_iso() -> str:
    return _dt.datetime.now().astimezone().isoformat(timespec="seconds")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def compress(payload: bytes, profile: dict) -> bytes:
    _bootstrap()
    import zstandard as zstd
    params = zstd.ZstdCompressionParameters.from_level(
        profile["level"], window_log=profile["window_log"],
        write_content_size=profile["content_size"],
        write_checksum=profile["checksum"], write_dict_id=0)
    obj = zstd.ZstdCompressor(compression_params=params).compressobj()
    parts = []
    chunk = profile.get("chunk") or 16384
    for i in range(0, len(payload), chunk):
        parts.append(obj.compress(payload[i:i + chunk]))
    parts.append(obj.flush())
    return b"".join(parts)


def decompress(frame: bytes) -> bytes:
    _bootstrap()
    import zstandard as zstd
    with zstd.ZstdDecompressor().stream_reader(
            io.BytesIO(frame), read_across_frames=False) as reader:
        return reader.read()


def order_key(name: str) -> tuple[int, str]:
    """Rank member names by the official directory order."""
    lowered = name.lower()
    if lowered == "data update.jpg":
        return (1, lowered)
    if lowered.endswith(".dbc"):
        return (0, lowered)
    if lowered.endswith(".aom"):
        return (2, lowered)
    return (3, lowered)


# ------------------------------------------------------------------ repair ---
def repair_archive(path: Path, out_path: Path, allow_overwrite: bool) -> dict:
    _bootstrap()
    import modding_editor_fmf_crypto as crypt
    from modding_read_fmf import DirectoryReader

    result: dict = {
        "input": str(path),
        "input_sha256": None,
        "output": str(out_path),
        "status": "refused",
        "changes": [],
        "problems": [],
    }
    if not path.is_file():
        result["problems"].append(f"input missing: {path}")
        return result
    if out_path.exists() and not allow_overwrite:
        result["problems"].append(f"output exists (refusing to overwrite): {out_path}")
        return result

    raw = path.read_bytes()
    result["input_sha256"] = sha256(raw)
    try:
        archive = crypt.parse_archive(path)
    except Exception as exc:
        result["problems"].append(f"parse failed: {exc}")
        return result
    if archive["container_tag"] != "afe.":
        result["problems"].append(
            f"only editor-data afe. archives are repaired, got {archive['container_tag']}")
        return result

    # 1. rebuild each member with the official frame profile where applicable
    rebuilt: list[dict] = []
    for record, envelope, body in archive["entries"]:
        name = record["path"].rsplit("/", 1)[-1]
        try:
            plain = crypt.decrypt_body(envelope, body)
        except Exception as exc:
            result["problems"].append(f"decrypt {name} failed: {exc}")
            return result
        new_plain = plain
        new_frame_params = None
        if name.lower().endswith(".dbc") and plain[:9][2:6] == b"cbd.":
            prefix, frame = plain[:9], plain[9:]
            payload = decompress(frame)
            new_frame = compress(payload, OFFICIAL_DBC_PROFILE)
            new_plain = prefix + new_frame
            result["changes"].append({
                "member": name, "action": "recoded dbc frame",
                "payload_sha256_before": sha256(payload),
                "payload_sha256_after": sha256(decompress(new_frame)),
                "frame_size_before": len(frame),
                "frame_size_after": len(new_frame),
            })
            new_frame_params = OFFICIAL_DBC_PROFILE
        rebuilt.append({"name": name, "path": record["path"], "plain": new_plain,
                        "time_fields": record["time_fields"],
                        "frame": new_frame_params,
                        "was_frame": plain[:4] == ZSTD_MAGIC or
                        (plain[:9][2:6] == b"cbd.")})

    # 2. directory order -> official order
    before_order = [m["name"] for m in rebuilt]
    after = sorted(rebuilt, key=lambda m: order_key(m["name"]))
    after_order = [m["name"] for m in after]
    if before_order != after_order:
        result["changes"].append({"action": "reordered directory entries",
                                  "before": before_order, "after": after_order})

    # 3. rebuild data region + directory with the official directory profile
    data_region = bytearray()
    offsets: dict[str, dict] = {}
    for member in after:
        key = os.urandom(16)
        iv = os.urandom(16)
        import secrets as _secrets  # noqa: F401  (urandom is sufficient here)
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
        encryptor = Cipher(algorithms.AES(key), modes.CTR(iv)).encryptor()
        ciphertext = encryptor.update(member["plain"]) + encryptor.finalize()
        envelope = struct.pack("<II", 16, 16) + key + iv
        packed = envelope + ciphertext
        offsets[member["path"]] = {"offset": len(data_region),
                                   "packed_size": len(packed),
                                   "size": len(member["plain"]),
                                   "time_fields": member["time_fields"]}
        data_region.extend(packed)

    # Rebuild the directory payload preserving the original tree shape.
    directory_payload = rebuild_directory(archive, after, offsets)
    dir_frame = compress(directory_payload, OFFICIAL_DIR_PROFILE)
    result["changes"].append({
        "action": "re-encoded directory frame",
        "payload_sha256": sha256(directory_payload),
        "frame_size": len(dir_frame),
        "profile": OFFICIAL_DIR_PROFILE,
    })

    header = AFE_MAGIC + struct.pack("<QQ", 0, 17) + b"\x00"
    toc = 9 + (len(header) - 9) + len(data_region)
    toc_relative = toc - 9
    header = AFE_MAGIC + struct.pack("<QQ", toc_relative, 17) + b"\x00"
    output = header + bytes(data_region) + DIRECTORY_MAGIC + dir_frame

    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_name(out_path.name + f".tmp{os.getpid()}")
    tmp.write_bytes(output)
    os.replace(tmp, out_path)

    result.update({
        "output_sha256": sha256(output),
        "output_size": len(output),
        "members": [m["name"] for m in after],
        "status": "repaired",
    })
    return result


def rebuild_directory(archive: dict, members: list[dict],
                      offsets: dict) -> bytes:
    """Rebuild the directory payload via the shared serializer, official order.

    The shared ``serialize_directory`` writes each file list in the order given,
    so ordering is controlled by how the tree dict is built here rather than by
    a ``sorted()`` call.
    """
    _bootstrap()
    from modding_editor_fmf_write import serialize_directory

    def rel(member: dict) -> str:
        parts = member["path"].split("/")
        return "/".join(parts[1:]) if len(parts) > 1 else member["path"]

    root_name = members[0]["path"].split("/")[0] if members else "root"

    def file_item(member: dict) -> dict:
        name = member["name"]
        stem, dot, ext = name.rpartition(".")
        if not stem:                      # no dot: whole name is the stem
            stem, ext = name, ""
        elif dot:
            ext = "." + ext               # official directory stores the dot
        return {"path": member["path"], "name": stem, "extension": ext,
                "time_fields": member["time_fields"]}

    top = [m for m in members if "/" not in rel(m)]
    nested: dict[str, list[dict]] = {}
    for m in members:
        parts = rel(m).split("/")
        if len(parts) > 1:
            nested.setdefault(parts[0], []).append(m)

    tree = {
        "name": root_name,
        "files": [file_item(m) for m in top],
        "directories": {
            dirname: {
                "name": dirname,
                "files": [file_item(m) for m in nested[dirname]],
                "directories": {},
            }
            for dirname in sorted(nested)
        },
    }
    offset_map = {path: {"offset": info["offset"],
                         "packed_size": info["packed_size"],
                         "size": info["size"]}
                  for path, info in offsets.items()}
    return serialize_directory(tree, offset_map)


# ---------------------------------------------------------------- selftest ---
def cmd_selftest(args) -> int:
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    checks: list[dict] = []

    def add(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": str(detail)[:400]})

    _bootstrap()
    try:
        import zstandard  # noqa: F401
        import modding_editor_fmf_crypto  # noqa: F401
        add("deps_importable", True, "zstandard + crypto stack")
    except Exception as exc:
        add("deps_importable", False, exc)
        report = {"ok": False, "checks": checks}
        (out_dir / "repair_selftest.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
        print(json.dumps(report, ensure_ascii=False, indent=1))
        return 1

    import b61_frame_profile as fp

    # 1. our compressor must emit exactly the measured official headers
    payload = b"b61 repair selftest payload " * 64
    dir_frame = compress(payload, OFFICIAL_DIR_PROFILE)
    hdr = fp.frame_header(dir_frame)
    add("dir_profile_wd", hdr.get("window_descriptor") == "0x50",
        hdr.get("window_descriptor"))
    add("dir_profile_checksum", hdr.get("checksum") is True, hdr.get("checksum"))
    add("dir_profile_no_content_size", hdr.get("content_size_flag") == 0,
        hdr.get("content_size_flag"))
    add("dir_profile_roundtrip", decompress(dir_frame) == payload, "payload ok")

    dbc_frame = compress(payload, OFFICIAL_DBC_PROFILE)
    hdr2 = fp.frame_header(dbc_frame)
    add("dbc_profile_wd", hdr2.get("window_descriptor") == "0x60",
        hdr2.get("window_descriptor"))
    add("dbc_profile_checksum", hdr2.get("checksum") is True, hdr2.get("checksum"))
    add("dbc_profile_roundtrip", decompress(dbc_frame) == payload, "payload ok")

    # 2. the profile we emit must be accepted by the official profile checker
    conforming = {
        "directory": {"header": hdr},
        "members": [{"name": "<stem>.dbc", "ext": "dbc", "header": hdr2},
                    {"name": "data update.jpg", "ext": "jpg", "stored_raw": True},
                    {"name": "details.aom", "ext": "aom", "stored_raw": True}],
    }
    devs = [f for f in fp.check_profile(conforming) if f["level"] != "info"]
    add("emitted_headers_conform", not devs, devs)

    # 3. directory ordering helper
    add("order_dbc_first", order_key("x.dbc") < order_key("data update.jpg"),
        "dbc before jpg")
    add("order_jpg_before_aom", order_key("data update.jpg") < order_key("a.aom"),
        "jpg before aom")

    # 4. real repair round-trip on an official sample (payload must survive)
    sample = Path(args.source)
    if sample.is_file():
        target = out_dir / "selftest_repaired.fmf"
        target.unlink(missing_ok=True)
        res = repair_archive(sample, target, allow_overwrite=True)
        add("repair_runs", res.get("status") == "repaired", res.get("problems"))
        if res.get("status") == "repaired":
            prof = fp.profile_archive(target, quick=True)
            dev = [f for f in fp.check_profile(prof) if f["level"] != "info"]
            add("repair_conforms", not dev, [d["what"] for d in dev])
            src = fp.profile_archive(sample, quick=True)
            src_dbc = {m["name"]: m.get("payload_sha256")
                       for m in src["members"] if m.get("ext") == "dbc"}
            new_dbc = {m["name"]: m.get("payload_sha256")
                       for m in prof["members"] if m.get("ext") == "dbc"}
            add("repair_preserves_payload", src_dbc == new_dbc,
                {"before": src_dbc, "after": new_dbc})
            add("repair_preserves_member_count",
                len(src["members"]) == len(prof["members"]),
                f"{len(src['members'])} -> {len(prof['members'])}")
    else:
        add("repair_source_present", False, f"missing {sample}")

    # 5. won't overwrite without permission
    if sample.is_file():
        existing = out_dir / "selftest_no_overwrite.fmf"
        existing.write_bytes(b"keep me")
        res2 = repair_archive(sample, existing, allow_overwrite=False)
        add("refuses_overwrite", res2.get("status") == "refused" and
            existing.read_bytes() == b"keep me", res2.get("problems"))
        existing.unlink(missing_ok=True)

    report = {"generated_at": now_iso(),
              "ok": all(c["ok"] for c in checks), "checks": checks}
    (out_dir / "repair_selftest.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"ok": report["ok"],
                      "out": str(out_dir / "repair_selftest.json"),
                      "failed": [c for c in checks if not c["ok"]]},
                     ensure_ascii=False, indent=1))
    return 0 if report["ok"] else 1


# -------------------------------------------------------------------- main ---
def cmd_repair(args) -> int:
    _bootstrap()
    import b61_frame_profile as fp

    src = Path(args.input)
    out_path = Path(args.out_file) if args.out_file else \
        Path(args.out) / f"{src.stem}-b61-repaired.fmf"
    res = repair_archive(src, out_path, allow_overwrite=args.allow_overwrite)
    verify = None
    if res.get("status") == "repaired":
        prof = fp.profile_archive(out_path, quick=True)
        devs = [f for f in fp.check_profile(prof) if f["level"] != "info"]
        verify = {"conforms": not devs,
                  "deviations": [d["what"] for d in devs],
                  "remaining_notes": [f["detail"] for f in
                                      fp.check_profile(prof)
                                      if f["level"] == "info"]}
        res["verify"] = verify
        report = Path(args.report_dir)
        report.mkdir(parents=True, exist_ok=True)
        (report / f"repair_{src.stem}.json").write_text(
            json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: res.get(k) for k in
                      ("status", "problems", "output", "output_sha256",
                       "changes", "verify")}, ensure_ascii=False, indent=1))
    if res.get("status") != "repaired":
        return 1
    return 0 if (verify or {}).get("conforms") else 1


def main() -> int:
    ap = argparse.ArgumentParser(
        prog="b61_container_repair.py",
        description="Rewrite an editor-data afe. archive with the measured "
                    "official frame/container profile (prototype, not a delivery).",
        formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    sub = ap.add_subparsers(dest="cmd")

    p = sub.add_parser("repair", help="produce a profile-conforming rewrite")
    p.add_argument("--input", required=True)
    p.add_argument("--out", default=str(OUT_DIR))
    p.add_argument("--out-file", default=None,
                   help="explicit output path (default <out>/<stem>-b61-repaired.fmf)")
    p.add_argument("--report-dir", default=str(REPORT_DIR))
    p.add_argument("--allow-overwrite", action="store_true")

    p_self = sub.add_parser("selftest", help="offline self-test")
    p_self.add_argument("--out", default=str(OUT_DIR))
    p_self.add_argument("--source",
                        default=r"<work-root>/fm24_worktree/b56/scratch/b56_cua"
                                r"\b56-oracle-eu-shortname-1407.fmf")

    args = ap.parse_args()
    if args.cmd == "repair":
        return cmd_repair(args)
    if args.cmd == "selftest":
        return cmd_selftest(args)
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
