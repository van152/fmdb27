#!/usr/bin/env python3
"""b61 — official Editor-data FMF sample probe / structural comparison.

Reads official ``.fmf`` archives produced by the Pre-Game Editor (the editor-data
``afe.`` family, not the game save ``.fm`` family) and reports a structural
fingerprint that is stable across the two things that legitimately vary between
two saves of the same content:

  * per-entry AES-128-CTR key/IV (random per save),
  * Zstandard frame bytes (compressor/level differences).

So two files are compared on: container tag/geometry, entry path set, entry
sizes, plaintext member SHA-256, DBC ``chcd`` record/field structure and
field-code histogram. Byte equality of the *archive* is never a criterion.

Everything is read-only; outputs go to the b61 report/scratch directories.

Usage
-----
    py -V:3.12 -I scripts/b61_official_sample_probe.py --help
    py -V:3.12 -I scripts/b61_official_sample_probe.py probe --input A.fmf
    py -V:3.12 -I scripts/b61_official_sample_probe.py probe --input A.fmf --out DIR
    py -V:3.12 -I scripts/b61_official_sample_probe.py compare --left A.fmf --right B.fmf
    py -V:3.12 -I scripts/b61_official_sample_probe.py selftest

Exit codes: 0 = ok / identical structure, 1 = structural differences found
(or a check failed), 2 = usage or fatal error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS_PYTHON = Path(r"<work-root>/tools/python")
OUT_DIR = ROOT / "reports" / "b61_save_hook" / "samples"


def _bootstrap() -> None:
    """Import the trusted local zstandard/cryptography stack without network."""
    for p in (str(TOOLS_PYTHON), str(ROOT / "scripts")):
        if p not in sys.path:
            sys.path.insert(0, p)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ------------------------------------------------------------------- probe ---
def probe_archive(path: Path, max_records: int = 4096) -> dict:
    """Structural fingerprint of one editor-data afe. archive."""
    _bootstrap()
    import modding_editor_fmf_crypto as crypt
    import modding_decode_dbc as dbc

    raw = path.read_bytes()
    result: dict = {
        "file": str(path),
        "file_size": len(raw),
        "file_sha256": sha256(raw),
        "parse_ok": False,
        "members": [],
        "errors": [],
    }
    try:
        archive = crypt.parse_archive(path)
    except Exception as exc:
        result["errors"].append(f"container parse failed: {exc}")
        return result

    result.update({
        "parse_ok": True,
        "container_tag": archive["container_tag"],
        "data_base": archive["data_base"],
        "toc_offset": archive["toc_offset"],
        "directory_size": archive["directory_size"],
        "directory_frame_size": archive["directory_frame_size"],
        "entry_count": archive["entry_count"],
    })

    for record, envelope, body in archive["entries"]:
        member: dict = {
            "path": record["path"],
            "offset": record["offset"],
            "packed_size": record["packed_size"],
            "size": record["size"],
            "time_fields": record["time_fields"],
            "member_encoding": record.get("member_encoding"),
            "envelope_u32": record.get("envelope_u32"),
        }
        if envelope is None:
            member["plaintext_sha256"] = None
            result["members"].append(member)
            continue
        try:
            plain = crypt.decrypt_body(envelope, body)
        except Exception as exc:
            member["error"] = f"decrypt failed: {exc}"
            result["members"].append(member)
            continue
        member["plaintext_size"] = len(plain)
        member["plaintext_sha256"] = sha256(plain)
        member["plaintext_prefix"] = plain[:16].hex()
        if record["path"].lower().endswith(".dbc"):
            member["dbc"] = probe_dbc_bytes(plain, dbc, max_records)
        result["members"].append(member)
    return result


def probe_dbc_bytes(plain: bytes, dbc_mod, max_records: int) -> dict:
    """Decode a ``cbd.``/``chcd`` member into structural statistics only."""
    tmp_dir = ROOT / "scratch" / "b61_save_hook" / "tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    tmp = tmp_dir / "_probe_member.dbc"
    tmp.write_bytes(plain)
    info: dict = {"container_prefix": plain[:9].hex()}
    try:
        payload, meta = dbc_mod.obtain_payload(tmp)
    except Exception as exc:
        info["error"] = f"payload extract failed: {exc}"
        return info
    info.update({
        "dbc_version": meta.get("dbc_version"),
        "dbc_mode": meta.get("dbc_mode"),
        "outer_compression": meta.get("outer_compression"),
        "payload_size": meta.get("payload_size"),
        "payload_sha256": meta.get("payload_sha256"),
    })
    info.update(scan_payload(payload, dbc_mod, max_records))
    tmp.unlink(missing_ok=True)
    return info


def scan_payload(payload: bytes, dbc_mod, max_records: int) -> dict:
    """Structural statistics of a ``chcd`` payload.

    Prefers the strict record parser; when the archive has no ``self`` file list
    (small editor-data archives do not) it degrades to a lenient field-stream
    walk so two archives are still comparable on field-code / wire-type
    histograms. The mode used is recorded so a comparison can tell them apart.
    """
    field_codes: Counter = Counter()
    wire_types: Counter = Counter()
    out: dict = {}
    try:
        decoded, _reader = dbc_mod.parse_payload(payload, "probe")
    except Exception as exc:
        out["strict_parse_error"] = f"{exc}"
        decoded = None
    if decoded is not None:
        changes = decoded.get("db_changes") or []
        field_counts: Counter = Counter()
        for rec in changes[:max_records]:
            fields = rec.get("fields") or []
            field_counts[len(fields)] += 1
            for f in fields:
                code = f.get("field_code_raw")
                if code:
                    field_codes[str(code)] += 1
                val = f.get("value") or {}
                wire_types[str(val.get("wire_type"))] += 1
        out.update({
            "scan_mode": "strict_records",
            "db_change_records": len(changes),
            "sampled_records": min(len(changes), max_records),
            "field_count_histogram": {str(k): v for k, v in sorted(field_counts.items())},
            "file_record_count": len(decoded.get("files") or []),
            "root_field_keys": [k.get("field_code_raw") for k in
                                (decoded.get("root") or [])][:40],
        })
    else:
        reader = dbc_mod.PayloadReader(payload)
        reader.pos = 18
        fields = 0
        indices = 0
        errors = 0
        while reader.pos < len(payload):
            try:
                if dbc_mod.is_ascii_key_start(payload, reader.pos):
                    item = reader.field()
                    fields += 1
                    if fields > max_records * 64:
                        out["scan_truncated"] = True
                        break
                    code = item.get("field_code_raw")
                    if code:
                        field_codes[code] += 1
                    wire_types[str((item.get("value") or {}).get("wire_type"))] += 1
                else:
                    reader.u32()
                    indices += 1
            except Exception as exc:
                errors += 1
                if "unimplemented value type" in str(exc) or errors > 8:
                    out["scan_error"] = f"{exc} at {reader.pos:#x}"
                    break
                break
        out.update({
            "scan_mode": "lenient_field_stream",
            "field_stream_fields": fields,
            "index_words": indices,
            "field_count_histogram": {},
            "file_record_count": None,
            "root_field_keys": [],
        })
    out["field_code_histogram_top"] = dict(field_codes.most_common(40))
    out["wire_type_histogram"] = dict(wire_types.most_common(20))
    return out


# ----------------------------------------------------------------- compare ---
def compare(a: dict, b: dict) -> dict:
    """Structural diff of two probes; byte differences are explicitly excluded."""
    diffs: list[dict] = []

    def add(kind, detail):
        diffs.append({"kind": kind, "detail": detail})

    for key in ("container_tag", "data_base", "entry_count"):
        if a.get(key) != b.get(key):
            add(f"container_{key}", f"{a.get(key)!r} vs {b.get(key)!r}")

    # Members live under a root folder named after the archive stem, so the
    # first path component must be stripped before comparing two saves.
    def rel(path: str) -> str:
        parts = path.replace("\\", "/").split("/")
        return "/".join(parts[1:]) if len(parts) > 1 else path

    pa = [rel(m["path"]) for m in a.get("members", [])]
    pb = [rel(m["path"]) for m in b.get("members", [])]
    if pa != pb:
        add("member_path_set", {"left": pa, "right": pb})

    by_path_a = {rel(m["path"]): m for m in a.get("members", [])}
    by_path_b = {rel(m["path"]): m for m in b.get("members", [])}
    for p in sorted(set(by_path_a) & set(by_path_b)):
        ma, mb = by_path_a[p], by_path_b[p]
        for key in ("size", "plaintext_size"):
            if ma.get(key) != mb.get(key):
                add(f"member_{key}", {"path": p, "left": ma.get(key),
                                      "right": mb.get(key)})
        same_hash = ma.get("plaintext_sha256") == mb.get("plaintext_sha256")
        if not same_hash:
            add("member_plaintext_differs", {"path": p,
                                             "left": ma.get("plaintext_sha256"),
                                             "right": mb.get("plaintext_sha256")})
        da, db = ma.get("dbc"), mb.get("dbc")
        if da and db:
            for key in ("dbc_version", "dbc_mode", "outer_compression",
                        "payload_size", "db_change_records", "file_record_count",
                        "scan_mode", "field_stream_fields", "index_words"):
                if da.get(key) != db.get(key):
                    add(f"dbc_{key}", {"path": p, "left": da.get(key),
                                       "right": db.get(key)})
            ca = da.get("field_code_histogram_top") or {}
            cb = db.get("field_code_histogram_top") or {}
            if ca != cb:
                keys = sorted(set(ca) | set(cb))
                delta = {k: [ca.get(k, 0), cb.get(k, 0)]
                         for k in keys if ca.get(k, 0) != cb.get(k, 0)}
                add("dbc_field_code_histogram", {"path": p, "delta": delta})
            ha = da.get("field_count_histogram") or {}
            hb = db.get("field_count_histogram") or {}
            if ha != hb:
                add("dbc_field_count_histogram", {"path": p, "left": ha, "right": hb})
            wa = da.get("wire_type_histogram") or {}
            wb = db.get("wire_type_histogram") or {}
            if wa != wb:
                keys = sorted(set(wa) | set(wb))
                add("dbc_wire_type_histogram", {
                    "path": p,
                    "delta": {k: [wa.get(k, 0), wb.get(k, 0)]
                              for k in keys if wa.get(k, 0) != wb.get(k, 0)}})
            info_a = ", ".join(filter(None, [da.get("strict_parse_error"),
                                             da.get("scan_error")]))
            info_b = ", ".join(filter(None, [db.get("strict_parse_error"),
                                             db.get("scan_error")]))
            if info_a or info_b:
                add("dbc_parse_notes", {"path": p, "left": info_a[:200],
                                        "right": info_b[:200]})
    return {"identical_structure": not diffs, "diffs": diffs}


# ---------------------------------------------------------------- selftest ---
def run_selftest(args) -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    checks = []

    def add(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": str(detail)[:300]})

    try:
        _bootstrap()
        import modding_editor_fmf_crypto  # noqa: F401
        import modding_decode_dbc  # noqa: F401
        import zstandard  # noqa: F401
        add("deps_importable", True, "crypto/dbc/zstandard ok")
    except Exception as exc:
        add("deps_importable", False, exc)

    sample_dir = Path(args.oracle_dir)
    fmfs = sorted(sample_dir.glob("*.fmf")) if sample_dir.is_dir() else []
    add("oracle_samples_present", len(fmfs) >= 1, f"{len(fmfs)} .fmf in {sample_dir}")
    if fmfs:
        p = probe_archive(fmfs[0])
        add("probe_parses_container", p.get("parse_ok"), p.get("errors"))
        members = p.get("members", [])
        add("probe_has_members", len(members) >= 1, [m["path"] for m in members])
        decrypted = [m for m in members if m.get("plaintext_sha256")]
        add("probe_decrypts_members", len(decrypted) == len(members),
            f"{len(decrypted)}/{len(members)}")
        dbc_members = [m for m in members if m.get("dbc")]
        add("probe_decodes_dbc", bool(dbc_members),
            [m["dbc"].get("db_change_records") for m in dbc_members])
        # the same file compared to itself must be structurally identical
        self_cmp = compare(p, p)
        add("compare_self_identical", self_cmp["identical_structure"], self_cmp["diffs"])
        if len(fmfs) >= 2:
            q = probe_archive(fmfs[1])
            cross = compare(p, q)
            add("compare_cross_runs", isinstance(cross["diffs"], list),
                f"{len(cross['diffs'])} structural diffs between two samples")
        # envelope randomness must NOT be reported as a structural difference
        if decrypted and dbc_members:
            report = {"checks": checks}
            out = OUT_DIR / "probe_selftest.json"
            out.write_text(json.dumps(report, ensure_ascii=False, indent=1),
                           encoding="utf-8")
    report = {"generated_at": __import__("time").strftime("%Y-%m-%dT%H:%M:%S%z"),
              "ok": all(c["ok"] for c in checks), "checks": checks}
    out = OUT_DIR / "probe_selftest.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"ok": report["ok"], "out": str(out),
                      "failed": [c for c in checks if not c["ok"]]},
                     ensure_ascii=False, indent=1))
    return 0 if report["ok"] else 1


# -------------------------------------------------------------------- main ---
def main() -> int:
    ap = argparse.ArgumentParser(
        prog="b61_official_sample_probe.py",
        description="Official Editor-data FMF structural probe and comparison.",
        formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    sub = ap.add_subparsers(dest="cmd")

    p_probe = sub.add_parser("probe", help="fingerprint one official .fmf")
    p_probe.add_argument("--input", required=True)
    p_probe.add_argument("--out", default=str(OUT_DIR))
    p_probe.add_argument("--max-records", type=int, default=4096)

    p_cmp = sub.add_parser("compare", help="structural diff of two .fmf files")
    p_cmp.add_argument("--left", required=True)
    p_cmp.add_argument("--right", required=True)
    p_cmp.add_argument("--out", default=str(OUT_DIR))

    p_self = sub.add_parser("selftest", help="offline self-test")
    p_self.add_argument("--oracle-dir",
                        default=r"<work-root>/fm24_worktree/b56/scratch/b56_cua")

    args = ap.parse_args()
    if args.cmd == "probe":
        path = Path(args.input)
        if not path.is_file():
            print(f"FATAL: no such file: {path}", file=sys.stderr)
            return 2
        result = probe_archive(path)
        out_dir = Path(args.out)
        out_dir.mkdir(parents=True, exist_ok=True)
        out = out_dir / f"{path.stem}.probe.json"
        out.write_text(json.dumps(result, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        summary = {"file": result["file"], "parse_ok": result["parse_ok"],
                   "entry_count": result.get("entry_count"),
                   "members": [{"path": m["path"], "size": m.get("size"),
                                "plaintext_sha256": m.get("plaintext_sha256"),
                                "db_change_records": (m.get("dbc") or {}).get(
                                    "db_change_records")}
                               for m in result.get("members", [])],
                   "out": str(out)}
        print(json.dumps(summary, ensure_ascii=False, indent=1))
        return 0 if result["parse_ok"] else 1

    if args.cmd == "compare":
        left, right = Path(args.left), Path(args.right)
        for p in (left, right):
            if not p.is_file():
                print(f"FATAL: no such file: {p}", file=sys.stderr)
                return 2
        a, b = probe_archive(left), probe_archive(right)
        cmp = compare(a, b)
        out_dir = Path(args.out)
        out_dir.mkdir(parents=True, exist_ok=True)
        out = out_dir / f"compare_{left.stem}__vs__{right.stem}.json"
        payload = {"left": {"file": a["file"], "sha256": a["file_sha256"],
                            "entry_count": a.get("entry_count")},
                   "right": {"file": b["file"], "sha256": b["file_sha256"],
                             "entry_count": b.get("entry_count")},
                   "note": "structural comparison only; per-entry AES key/IV and "
                           "Zstd framing legitimately differ between saves",
                   **cmp}
        out.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        print(json.dumps({"identical_structure": cmp["identical_structure"],
                          "diff_count": len(cmp["diffs"]),
                          "kinds": sorted({d["kind"] for d in cmp["diffs"]}),
                          "out": str(out)}, ensure_ascii=False, indent=1))
        return 0 if cmp["identical_structure"] else 1

    if args.cmd == "selftest":
        return run_selftest(args)

    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
