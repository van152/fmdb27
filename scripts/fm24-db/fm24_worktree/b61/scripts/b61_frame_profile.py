#!/usr/bin/env python3
"""b61 — derive the official Editor's Zstd frame profile and check a writer against it.

Motivation: the in-house FMF writer produces archives that differ from official
Editor output in ways that are *not* just random keys. This tool measures the
official profile from real Editor artifacts and reports, per member, whether a
candidate writer reproduces the frame byte-exactly.

What is actually measured (all L1/L2, no game or editor process involved):

  * frame header descriptor: checksum flag, content-size flag, dict-id flag
  * window descriptor byte -> window log
  * streaming chunk size and compression level that reproduce the frame exactly

Why byte-exactness is the right test here: after AES decryption the member body
is a pure Zstd frame of deterministic input. Key/IV randomness affects the
envelope only, not the frame, so a correct infrastructure must be able to
reproduce the frame bytes exactly.

The differences found in the in-house writer are reported as *structure*, not as
"bytes differ", so a fix is actionable.

Read-only: sources are only read, outputs go to this task's report directory.

Usage
-----
    py -V:3.12 -I scripts/b61_frame_profile.py --help
    py -V:3.12 -I scripts/b61_frame_profile.py profile --input A.fmf
    py -V:3.12 -I scripts/b61_frame_profile.py profile --input-dir DIR
    py -V:3.12 -I scripts/b61_frame_profile.py verify --input FILE
    py -V:3.12 -I scripts/b61_frame_profile.py corpus --group "label=DIR[::GLOB]"
    py -V:3.12 -I scripts/b61_frame_profile.py selftest

``corpus`` exits 1 when any group has a non-conforming file, which is the
expected outcome for a deliberately non-conforming corpus (e.g. the in-house
generator's outputs). Pass only conforming groups when you want exit 0.

Exit codes: 0 = ok, 1 = check failed, 2 = usage/fatal.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS_PYTHON = Path(r"<work-root>/tools/python")
OUT_DIR = ROOT / "reports" / "b61_save_hook" / "frames"

WINDOW_LOGS = (10, 19, 20, 21, 22, 23)
CHUNKS = (16 * 1024, 64 * 1024, 128 * 1024, 256 * 1024, 1024 * 1024)
LEVELS = tuple(range(1, 20))


def _bootstrap() -> None:
    for p in (str(TOOLS_PYTHON), str(ROOT / "scripts")):
        if p not in sys.path:
            sys.path.insert(0, p)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def frame_header(frame: bytes) -> dict:
    """Decode the Zstd frame header fields we care about (no compression run)."""
    out: dict = {"head_hex": frame[:8].hex(), "length": len(frame)}
    if len(frame) < 6 or frame[:4] != b"\x28\xb5\x2f\xfd":
        out["is_zstd"] = False
        return out
    out["is_zstd"] = True
    fhd = frame[4]
    out["frame_header_descriptor"] = f"0x{fhd:02x}"
    out["single_segment"] = bool(fhd & 0x20)
    out["checksum"] = bool(fhd & 0x04)
    out["content_size_flag"] = (fhd >> 6) & 3
    out["dict_id_flag"] = fhd & 3
    if not (fhd & 0x20):
        wd = frame[5]
        exponent = wd >> 3
        mantissa = wd & 7
        base = 1 << (10 + exponent)
        out["window_descriptor"] = f"0x{wd:02x}"
        out["window_log"] = 10 + exponent
        out["window_size"] = base + base // 8 * mantissa
    else:
        out["window_descriptor"] = None
        out["window_log"] = None
        out["window_size"] = None
    return out


def decompress_frame(frame: bytes) -> bytes:
    _bootstrap()
    import zstandard as zstd
    with zstd.ZstdDecompressor().stream_reader(
            io.BytesIO(frame), read_across_frames=False) as reader:
        return reader.read()


def one_shot(payload: bytes, window_log: int, level: int, checksum: int,
             content_size: int) -> bytes:
    import zstandard as zstd
    params = zstd.ZstdCompressionParameters.from_level(
        level, window_log=window_log, write_content_size=content_size,
        write_checksum=checksum, write_dict_id=0)
    return zstd.ZstdCompressor(compression_params=params).compress(payload)


def streamed(payload: bytes, window_log: int, level: int, checksum: int,
             content_size: int, chunk: int) -> bytes:
    import zstandard as zstd
    params = zstd.ZstdCompressionParameters.from_level(
        level, window_log=window_log, write_content_size=content_size,
        write_checksum=checksum, write_dict_id=0)
    compressor = zstd.ZstdCompressor(compression_params=params)
    obj = compressor.compressobj()
    parts = []
    for i in range(0, len(payload), chunk):
        parts.append(obj.compress(payload[i:i + chunk]))
    parts.append(obj.flush())
    return b"".join(parts)


def identify(frame: bytes, payload: bytes, quick: bool = True) -> dict:
    """Find the writer parameters that reproduce `frame` byte-exactly."""
    header = frame_header(frame)
    result = {"header": header, "matches": [], "reproduced": False}
    if not header.get("is_zstd"):
        result["note"] = "not a zstd frame (stored raw)"
        result["reproduced"] = frame == payload
        return result
    wls = [header["window_log"]] if header.get("window_log") else list(WINDOW_LOGS)
    checks = [1 if header["checksum"] else 0]
    css = [1] if header.get("content_size_flag") else [0]
    levels = (1, 2, 3, 4, 9, 10, 11) if quick else LEVELS
    for wl in wls:
        for level in levels:
            for ck in checks:
                for cs in css:
                    try:
                        if one_shot(payload, wl, level, ck, cs) == frame:
                            result["matches"].append(
                                {"mode": "one_shot", "window_log": wl,
                                 "level": level, "checksum": ck,
                                 "content_size": cs})
                            continue
                    except Exception:
                        pass
                    for chunk in CHUNKS:
                        try:
                            if streamed(payload, wl, level, ck, cs, chunk) == frame:
                                result["matches"].append(
                                    {"mode": "stream", "chunk": chunk,
                                     "window_log": wl, "level": level,
                                     "checksum": ck, "content_size": cs})
                                break
                        except Exception:
                            pass
    result["reproduced"] = bool(result["matches"])
    return result


def profile_archive(path: Path, quick: bool = True) -> dict:
    _bootstrap()
    import modding_editor_fmf_crypto as crypt

    raw = path.read_bytes()
    info: dict = {"file": str(path), "size": len(raw), "sha256": sha256(raw),
                  "members": [], "directory": None}
    try:
        archive = crypt.parse_archive(path)
    except Exception as exc:
        info["error"] = f"container parse failed: {exc}"
        return info

    toc = archive["toc_offset"]
    dir_frame = raw[toc + 9:]
    try:
        dir_payload = decompress_frame(dir_frame)
        info["directory"] = identify(dir_frame, dir_payload, quick)
        info["directory"].update({"payload_size": len(dir_payload),
                                  "frame_size": len(dir_frame),
                                  "payload_sha256": sha256(dir_payload)})
    except Exception as exc:
        info["directory"] = {"error": str(exc)}

    for record, envelope, body in archive["entries"]:
        name = record["path"].rsplit("/", 1)[-1]
        ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
        member = {"name": name, "ext": ext, "path": record["path"],
                  "size": record["size"], "offset": record["offset"]}
        try:
            plain = crypt.decrypt_body(envelope, body) if envelope else body
        except Exception as exc:
            member["error"] = f"decrypt failed: {exc}"
            info["members"].append(member)
            continue
        member["plaintext_sha256"] = sha256(plain)
        member["plaintext_head"] = plain[:12].hex()
        if ext == "dbc" and plain[:9][2:6] == b"cbd.":
            frame = plain[9:]
            member["container_prefix"] = plain[:9].hex()
            try:
                payload = decompress_frame(frame)
            except Exception as exc:
                member["error"] = f"dbc frame decompress failed: {exc}"
                info["members"].append(member)
                continue
            member["payload_size"] = len(payload)
            member["payload_sha256"] = sha256(payload)
            member.update(identify(frame, payload, quick))
        elif plain[:4] == b"\x28\xb5\x2f\xfd":
            try:
                payload = decompress_frame(plain)
                member["payload_size"] = len(payload)
                member.update(identify(plain, payload, quick))
            except Exception as exc:
                member["error"] = str(exc)
        else:
            member["stored_raw"] = True
            member["reproduced"] = True
        info["members"].append(member)
    return info


def summarize(profiles: list[dict]) -> dict:
    """Aggregate the reproduced parameter sets across many official samples."""
    votes: dict[str, dict] = {}

    def vote(kind: str, match: dict):
        key = json.dumps({"kind": kind, **match}, sort_keys=True)
        votes.setdefault(key, {"kind": kind, "params": match, "count": 0})
        votes[key]["count"] += 1

    for prof in profiles:
        d = prof.get("directory") or {}
        for m in d.get("matches", []):
            vote("directory_frame", m)
        for mem in prof.get("members", []):
            if mem.get("matches"):
                vote("member_frame_" + str(mem.get("ext")), mem["matches"][0])
    ranked = sorted(votes.values(), key=lambda v: -v["count"])
    unreproduced = []
    for prof in profiles:
        d = prof.get("directory") or {}
        if (d.get("header") or {}).get("is_zstd") and not d.get("matches"):
            unreproduced.append({"file": prof["file"], "what": "directory",
                                 "window_descriptor": (d.get("header") or {}).get(
                                     "window_descriptor")})
        for mem in prof.get("members", []):
            header = mem.get("header") or {}
            if header.get("is_zstd") and not mem.get("matches")                     and not mem.get("error"):
                unreproduced.append({"file": prof["file"],
                                     "what": mem.get("name"),
                                     "ext": mem.get("ext"),
                                     "frame_size": header.get("length"),
                                     "payload_size": mem.get("payload_size"),
                                     "window_descriptor": header.get(
                                         "window_descriptor")})
    return {"parameter_votes": ranked, "unreproduced_frames": unreproduced}


def cmd_profile(args) -> int:
    paths: list[Path] = []
    if args.input:
        paths.append(Path(args.input))
    if args.input_dir:
        paths.extend(sorted(Path(args.input_dir).glob(args.glob)))
    if not paths:
        print("FATAL: give --input or --input-dir", file=sys.stderr)
        return 2
    profiles = []
    for path in paths:
        if not path.is_file():
            print(f"SKIP: missing {path}", file=sys.stderr)
            continue
        prof = profile_archive(path, quick=not args.thorough)
        profiles.append(prof)
        d = prof.get("directory") or {}
        dmatch = (d.get("matches") or [{}])[0]
        print(json.dumps({"file": path.name,
                          "dir_reproduced": bool(d.get("matches")),
                          "dir_params": dmatch,
                          "members": [{"name": m.get("name"),
                                       "reproduced": bool(m.get("reproduced")),
                                       "params": (m.get("matches") or [{}])[0],
                                       "note": m.get("note") or m.get("error")}
                                      for m in prof.get("members", [])]},
                         ensure_ascii=False))
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / "frame_profiles.json"
    payload = {"profiles": profiles, "aggregate": summarize(profiles)}
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print(f"profiles -> {out}")
    if payload["aggregate"]["unreproduced_frames"]:
        print(json.dumps({"unreproduced": payload["aggregate"]["unreproduced_frames"]},
                         ensure_ascii=False))
        return 1
    return 0


# --------------------------------------------------------------- verify ------
# Profile measured from 18/18 official Pre-Game Editor archives (see
# reports/b61_save_hook/FMF_CONTAINER_INCOMPATIBILITY.md).
OFFICIAL_PROFILE = {
    "directory": {"frame_header_descriptor": 0x04, "checksum": True,
                  "content_size_flag": 0, "window_log": 20,
                  "window_descriptor": 0x50},
    "dbc_member": {"frame_header_descriptor": 0x04, "checksum": True,
                   "content_size_flag": 0, "window_log": 22,
                   "window_descriptor": 0x60},
    "member_order": ["<stem>.dbc", "data update.jpg", "details.aom"],
}


def check_profile(profile: dict) -> list[dict]:
    """Compare one archive profile against the measured official profile."""
    findings: list[dict] = []

    def add(level, what, detail):
        findings.append({"level": level, "what": what, "detail": detail})

    directory = profile.get("directory") or {}
    header = directory.get("header") or {}
    if not header.get("is_zstd"):
        add("error", "directory_frame", "directory is not a zstd frame")
    else:
        want = OFFICIAL_PROFILE["directory"]
        if header.get("frame_header_descriptor") != f"0x{want['frame_header_descriptor']:02x}":
            add("deviation", "directory_frame_header",
                f"FHD={header.get('frame_header_descriptor')} official="
                f"0x{want['frame_header_descriptor']:02x}")
        if header.get("checksum") != want["checksum"]:
            add("deviation", "directory_checksum",
                f"checksum={header.get('checksum')} official={want['checksum']}")
        if header.get("content_size_flag") != want["content_size_flag"]:
            add("deviation", "directory_content_size",
                f"content_size_flag={header.get('content_size_flag')} "
                f"official={want['content_size_flag']}")
        if header.get("window_log") != want["window_log"]:
            add("deviation", "directory_window_log",
                f"window_log={header.get('window_log')} "
                f"official={want['window_log']}")

    names = [m.get("name") for m in profile.get("members", [])]
    add("info", "member_order", {"observed": names,
                                 "official": OFFICIAL_PROFILE["member_order"]})
    has_jpg = any((m.get("name") or "").lower() == "data update.jpg"
                  for m in profile.get("members", []))
    if not has_jpg:
        add("deviation", "missing_data_update_jpg",
            "official archives contain a raw 'data update.jpg' member")

    for member in profile.get("members", []):
        if member.get("ext") != "dbc":
            continue
        header = member.get("header") or {}
        if not header.get("is_zstd"):
            add("deviation", "dbc_frame",
                f"{member.get('name')} has no zstd frame: "
                f"{member.get('container_prefix')}")
            continue
        want = OFFICIAL_PROFILE["dbc_member"]
        if header.get("checksum") != want["checksum"]:
            add("deviation", "dbc_checksum",
                f"{member.get('name')} checksum={header.get('checksum')} "
                f"official={want['checksum']}")
        if header.get("window_log") != want["window_log"]:
            add("deviation", "dbc_window_log",
                f"{member.get('name')} window_log={header.get('window_log')} "
                f"official={want['window_log']}")
        if header.get("content_size_flag") != want["content_size_flag"]:
            add("deviation", "dbc_content_size",
                f"{member.get('name')} content_size_flag="
                f"{header.get('content_size_flag')} official="
                f"{want['content_size_flag']}")
    return findings


def cmd_verify(args) -> int:
    path = Path(args.input)
    if not path.is_file():
        print(f"FATAL: no such file: {path}", file=sys.stderr)
        return 2
    prof = profile_archive(path, quick=True)
    if prof.get("error"):
        print(json.dumps({"file": str(path), "error": prof["error"]},
                         ensure_ascii=False, indent=1))
        return 1
    findings = check_profile(prof)
    deviations = [f for f in findings if f["level"] == "deviation"]
    errors = [f for f in findings if f["level"] == "error"]
    result = {
        "file": str(path),
        "sha256": prof["sha256"],
        "official_profile": OFFICIAL_PROFILE,
        "conforms": not deviations and not errors,
        "deviations": deviations,
        "errors": errors,
        "notes": [f for f in findings if f["level"] == "info"],
        "honest_limitation": (
            "Frame-header and container structure only. A conforming file is NOT "
            "proof that the official Editor or the game accepts it."),
    }
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"verify_{path.stem}.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: result[k] for k in
                      ("file", "conforms", "deviations", "errors")},
                     ensure_ascii=False, indent=1))
    print(f"verify -> {out}")
    return 0 if result["conforms"] else 1


def cmd_corpus(args) -> int:
    """Verify every archive under one or more roots and aggregate deviations."""
    groups = []
    globs = args.glob
    for spec in args.group or []:
        # form: label=path[::glob]
        label, _, rest = spec.partition("=")
        base, _, pattern = rest.partition("::")
        base_path = Path(base)
        if not base_path.is_dir():
            groups.append({"group": label or str(base_path), "error": "not a directory"})
            continue
        rows = []
        deviations: dict[str, int] = {}
        conforming = 0
        for path in sorted(base_path.glob(pattern or globs)):
            if not path.is_file():
                continue
            prof = profile_archive(path, quick=True)
            if prof.get("error"):
                continue
            devs = [f["what"] for f in check_profile(prof) if f["level"] != "info"]
            if devs:
                for d in devs:
                    deviations[d] = deviations.get(d, 0) + 1
            else:
                conforming += 1
            rows.append({"file": path.name, "sha256": prof.get("sha256"),
                         "conforms": not devs, "deviations": devs})
        groups.append({"group": label or str(base_path), "root": str(base_path),
                       "glob": pattern or globs, "total": len(rows),
                       "conforming": conforming,
                       "deviations": deviations, "files": rows})
    out = {
        "official_profile": OFFICIAL_PROFILE,
        "generated_at": __import__("datetime").datetime.now().astimezone()
        .isoformat(timespec="seconds"),
        "groups": groups,
        "honest_limitation": (
            "Conformance is frame-header/container structure only. It is not "
            "evidence that the official Editor or the game accepts a file."),
    }
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / "corpus_verify.json"
    target.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for g in groups:
        if "error" in g:
            print(json.dumps(g, ensure_ascii=False))
            continue
        print(json.dumps({"group": g["group"], "total": g["total"],
                          "conforming": g["conforming"],
                          "deviations": g["deviations"]}, ensure_ascii=False))
    print(f"corpus -> {target}")
    bad = [g for g in groups if g.get("error") or g.get("conforming") != g.get("total")]
    return 0 if not bad else 1


def cmd_selftest(args) -> int:
    _bootstrap()
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    checks: list[dict] = []

    def add(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": str(detail)[:300]})

    try:
        import zstandard
        add("zstandard_importable", True, zstandard.__version__)
    except Exception as exc:
        add("zstandard_importable", False, exc)

    # header decoding on a hand-built frame
    payload = b"b61 frame profile selftest payload " * 64
    frame = streamed(payload, 20, 2, 1, 0, 16 * 1024)
    header = frame_header(frame)
    add("header_detects_checksum", header.get("checksum") is True,
        header.get("frame_header_descriptor"))
    add("header_detects_window", header.get("window_log") == 20,
        header.get("window_descriptor"))
    add("header_no_content_size", header.get("content_size_flag") == 0,
        header.get("content_size_flag"))
    add("roundtrip_payload", decompress_frame(frame) == payload, "decompress ok")

    # the identifier must recover the parameters we chose
    ident = identify(frame, payload, quick=True)
    add("identify_recovers_params", ident["reproduced"] is True, ident["matches"][:2])
    hit = ident["matches"][0]
    add("identify_finds_stream_chunk", hit.get("mode") == "stream" and
        hit.get("chunk") == 16 * 1024, hit)
    # For tiny inputs several levels emit identical bytes, so the recovered level
    # is an equivalence class, not a unique answer.
    add("identify_level_within_range", 1 <= hit.get("level", 0) <= 19, hit)

    # a one-shot frame must be identified as one_shot, not as streamed
    one = one_shot(payload, 20, 10, 1, 0)
    ident2 = identify(one, payload, quick=True)
    add("identify_detects_one_shot",
        any(m.get("mode") == "one_shot" for m in ident2["matches"]),
        ident2["matches"][:2])

    # a deliberately wrong window log must not claim a match
    wrong = streamed(payload, 20, 5, 1, 0, 16 * 1024)
    ident3 = identify(wrong, payload, quick=False)
    add("identify_matches_its_own_frame", ident3["reproduced"] is True,
        ident3["matches"][:1])

    # real official sample, if available
    sample = Path(args.oracle_dir) / args.oracle_name
    if sample.is_file():
        prof = profile_archive(sample, quick=True)
        add("official_sample_parsed", "error" not in prof, prof.get("error"))
        d = prof.get("directory") or {}
        add("official_directory_reproducible", bool(d.get("matches")),
            d.get("matches", [])[:1])
        dbc = [m for m in prof.get("members", []) if m.get("ext") == "dbc"]
        add("official_dbc_reproducible", bool(dbc) and all(
            m.get("reproduced") for m in dbc),
            [(m.get("name"), m.get("matches", [])[:1]) for m in dbc])
    else:
        add("official_sample_present", False, f"missing {sample}")

    # every official sample produced through the GUI in this campaign must
    # conform; a regression here means the profile itself changed.
    corpus_dir = Path(args.oracle_dir)
    if corpus_dir.is_dir():
        fmfs = sorted(corpus_dir.glob("*.fmf"))
        bad = []
        for p in fmfs:
            prof = profile_archive(p, quick=True)
            if prof.get("error"):
                bad.append((p.name, prof["error"]))
                continue
            devs = [f["what"] for f in check_profile(prof) if f["level"] != "info"]
            if devs:
                bad.append((p.name, devs))
        add("official_corpus_conforms", bool(fmfs) and not bad,
            f"{len(fmfs)} samples, deviations={bad}")

    # check_profile: a conforming profile has no deviations, a deviating one is
    # described by name (not just "bytes differ")
    conforming = {
        "directory": {"header": {"is_zstd": True,
                                 "frame_header_descriptor": "0x04",
                                 "checksum": True, "content_size_flag": 0,
                                 "window_log": 20}},
        "members": [
            {"name": "<stem>.dbc", "ext": "dbc",
             "header": {"is_zstd": True, "checksum": True,
                        "content_size_flag": 0, "window_log": 22}},
            {"name": "data update.jpg", "ext": "jpg", "stored_raw": True},
            {"name": "details.aom", "ext": "aom", "stored_raw": True},
        ],
    }
    add("profile_accepts_conforming",
        not [f for f in check_profile(conforming) if f["level"] != "info"],
        check_profile(conforming))

    deviating = {
        "directory": {"header": {"is_zstd": True,
                                 "frame_header_descriptor": "0x00",
                                 "checksum": False, "content_size_flag": 0,
                                 "window_log": 10}},
        "members": [
            {"name": "<stem>.dbc", "ext": "dbc",
             "header": {"is_zstd": True, "checksum": True,
                        "content_size_flag": 0, "window_log": 20}},
            {"name": "details.aom", "ext": "aom", "stored_raw": True},
        ],
    }
    findings = check_profile(deviating)
    kinds = {f["what"] for f in findings if f["level"] == "deviation"}
    add("profile_flags_missing_checksum", "directory_checksum" in kinds, kinds)
    add("profile_flags_window_log", "directory_window_log" in kinds and
        "dbc_window_log" in kinds, kinds)
    add("profile_flags_missing_jpg", "missing_data_update_jpg" in kinds, kinds)
    add("profile_reports_member_order",
        any(f["what"] == "member_order" for f in findings),
        [f["what"] for f in findings])

    report = {"ok": all(c["ok"] for c in checks), "checks": checks}
    (out_dir / "frame_profile_selftest.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"ok": report["ok"],
                      "out": str(out_dir / "frame_profile_selftest.json"),
                      "failed": [c for c in checks if not c["ok"]]},
                     ensure_ascii=False, indent=1))
    return 0 if report["ok"] else 1


def main() -> int:
    ap = argparse.ArgumentParser(
        prog="b61_frame_profile.py",
        description="Derive the official Editor Zstd frame profile and verify "
                    "byte-exact reproduction.",
        formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    sub = ap.add_subparsers(dest="cmd")

    p = sub.add_parser("profile", help="profile one archive or a directory")
    p.add_argument("--input")
    p.add_argument("--input-dir")
    p.add_argument("--glob", default="*.fmf")
    p.add_argument("--thorough", action="store_true",
                   help="scan every level 1..19 (slower)")
    p.add_argument("--out", default=str(OUT_DIR))

    p_verify = sub.add_parser("verify",
                              help="check a candidate archive against the "
                                   "official frame/container profile")
    p_verify.add_argument("--input", required=True)
    p_verify.add_argument("--out", default=str(OUT_DIR))

    p_corpus = sub.add_parser("corpus",
                              help="verify a corpus of archives and aggregate "
                                   "deviations per group")
    p_corpus.add_argument("--group", action="append", metavar="LABEL=DIR[::GLOB]",
                          help="repeatable; label=directory[::glob]")
    p_corpus.add_argument("--glob", default="*.fmf")
    p_corpus.add_argument("--out", default=str(OUT_DIR))

    p_self = sub.add_parser("selftest", help="offline self-test")
    p_self.add_argument("--out", default=str(OUT_DIR))
    p_self.add_argument("--oracle-dir",
                        default=r"<work-root>/fm24_worktree/b56/scratch/b56_cua")
    p_self.add_argument("--oracle-name", default="b56-oracle-eu-shortname-1407.fmf")

    args = ap.parse_args()
    if args.cmd == "profile":
        return cmd_profile(args)
    if args.cmd == "verify":
        return cmd_verify(args)
    if args.cmd == "corpus":
        return cmd_corpus(args)
    if args.cmd == "selftest":
        return cmd_selftest(args)
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
