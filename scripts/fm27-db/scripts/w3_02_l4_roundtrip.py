"""W3-02/EXT-4 L4 round trip: rebuild a sentinel row, redirect the editor onto it, verify.

Pipeline
--------
1. Offline: patch one CLUB row (default DBID 680 / "Manchester United") in ``server_db.dat``
   and ``client_db.dat`` with the sentinel, repack the FMF container, and re-read the result
   from disk.  Field-level equivalence proves no unrelated byte changed.
2. Live: start one isolated editor.exe whose ``CreateFileW`` opens of the stock archives are
   transparently redirected to the rebuilt copies (``<game-root>`` is only ever read).
3. Evidence: A = redirect hit with a valid handle whose real size is the copy's size and whose
   bytes were actually read; B = ``load_database`` returned true, the CLUB factory built the
   full stock row count, and no fatal diagnostic was emitted; C = the sentinel is readable
   from the live process (memory scan / CLUB object).

Exit codes: 0 = L4 PASS, 1 = evidence incomplete, 2 = fatal.
"""
from __future__ import annotations

import argparse
import json
import re
import struct
import sys
from copy import deepcopy
from hashlib import sha256

import fm27_config as cfg
import w2_02_containers as fmf
import w3_01_table_roundtrip as codec
from w3_02_frida_probe import (CLUB_ROWS, MUTATED, OUT, SENTINEL, TASK, check, preflight,
                               run_live, save, save_json)

TABLE = 3
NAME_FIELD = (6,)
TARGET_DBID = 680
ARCHIVES = ("server", "client")
FATAL = re.compile(r"corrupt|invalid database|failed to load|cannot load|mismatch|unable to load",
                   re.I)


def members(archive):
    table = {entry["path"]: entry for entry in archive.members}
    check(len(table) == len(archive.members), f"{archive.name}: duplicate member path")
    return table


def repack(stock, target=None, payload=None):
    """Rebuild the verified v8 layout, optionally replacing one member's payload."""
    tree = deepcopy(stock.tree)
    body = bytearray()
    cursor = 0
    for entry in fmf.flatten_files(tree):
        frame = stock.member_frame(entry)
        check(entry["offset"] == cursor and len(frame) == entry["packed_size"],
              f"{stock.name}: member coverage gap at {entry['path']}")
        cursor += len(frame)
        entry["offset"] = len(body)
        if target is not None and entry["path"] == target:
            frame = fmf.compress_frame(payload)
            entry["size"] = len(payload)
            entry["packed_size"] = len(frame)
        body.extend(frame)
    check(stock.base + cursor == stock.toc, f"{stock.name}: uncovered member bytes")
    directory = fmf.serialize_directory_tree(tree)
    dir_frame = (stock.raw[stock.toc + 9:] if directory == stock.dir_raw
                 else fmf.compress_frame(directory))
    return (stock.raw[:21] + struct.pack("<Q", stock.base + len(body) - 21) +
            stock.raw[29:stock.base] + body + cfg.FMF_MAGIC + dir_frame)


def build(name: str, write: bool) -> dict:
    source = cfg.dat_path(f"{name}_db.dat")
    raw = source.read_bytes()
    stock = fmf.FmfArchive(raw, name)
    table = members(stock)
    target, = [p for p in table if p.rsplit("/", 1)[-1] == "table_3.dat"]
    payload = stock.member_payload(table[target])
    check(payload == codec.w2._archive(name).payload(TABLE), f"{name}: payload differs from W2")
    check(repack(stock) == raw, f"{name}: unedited container not byte-identical")

    header, rows, footer = codec.decode_table(name, TABLE, payload)
    rows = list(rows)
    check(len(rows) == CLUB_ROWS, f"{name}: unexpected CLUB row count {len(rows)}")
    hit = next((row for row in rows if row["dbid"] == TARGET_DBID), None)
    check(hit is not None, f"{name}: DBID {TARGET_DBID} not present")
    fields = codec.fields_at(codec.w2._archive(name), TABLE, payload, hit)
    before = next(value for key, _off, value, _kind in fields if key == NAME_FIELD)
    check(isinstance(before, str) and before != SENTINEL, f"{name}: unexpected name {before!r}")

    edited = [dict(row, fields=row["fields"] | {NAME_FIELD: SENTINEL})
              if row is hit else row for row in rows]
    new_payload = codec.encode_table(name, TABLE, header, iter(edited), footer)

    # Field-level equivalence: only the target row's name may differ.
    _h, replay, _f = codec.decode_table(name, TABLE, new_payload)
    differences = 0
    for original, rebuilt in zip(rows, replay, strict=True):
        check(original["ordinal"] == rebuilt["ordinal"] and original["dbid"] == rebuilt["dbid"]
              and original["uid"] == rebuilt["uid"] and original["flag"] == rebuilt["flag"],
              f"{name}: row identity changed")
        if original is hit:
            check(rebuilt["fields"][NAME_FIELD] == SENTINEL, f"{name}: sentinel not encoded")
            differences = sum(1 for key in original["fields"]
                              if original["fields"][key] != rebuilt["fields"][key])
            check(differences == 1, f"{name}: {differences} fields changed in target row")
        else:
            check(original["fields"] == rebuilt["fields"], f"{name}: unrelated row changed")

    packed = repack(stock, target, new_payload)
    path = MUTATED / source.name
    if write:
        save(path, packed)
        on_disk = path.read_bytes()
        check(on_disk == packed, f"{name}: on-disk copy differs from the rebuilt archive")
    else:
        on_disk = packed  # selftest stays in memory; existing copies may be older builds

    back = fmf.FmfArchive(on_disk, f"{name} rebuilt")
    rebuilt_members = members(back)
    check(list(table) == list(rebuilt_members), f"{name}: member order changed")
    for key, entry in table.items():
        if key != target:
            check(stock.member_frame(entry) == back.member_frame(rebuilt_members[key]),
                  f"{name}: untouched frame changed: {key}")
    readback = back.member_payload(rebuilt_members[target])
    check(readback == new_payload, f"{name}: repacked payload differs")

    offline, found = None, None
    _h, replayed, _f = codec.decode_table(name, TABLE, readback)
    for row in replayed:
        if row["dbid"] == TARGET_DBID:
            found = next(value for key, _o, value, _kind in
                         codec.fields_at(codec.w2._archive(name), TABLE, readback, row)
                         if key == NAME_FIELD)
            break
    offline = found == SENTINEL
    check(offline, f"{name}: offline read-back did not return the sentinel")

    return {
        "archive": source.name, "source": str(source), "copy": str(path),
        "member": target, "table_id": TABLE, "target_dbid": TARGET_DBID,
        "target_ordinal": hit["ordinal"], "field_path": list(NAME_FIELD),
        "before": before, "after": found, "offline_readback": offline,
        "changed_fields": differences, "unchanged_member_frames": len(table) - 1,
        "source_size": len(raw), "copy_size": len(on_disk),
        "source_sha256": sha256(raw).hexdigest(), "copy_sha256": sha256(on_disk).hexdigest(),
    }


def evaluate(capture, cases):
    runtime = capture.get("runtime", {})
    copies = {case["copy"].lower(): case for case in cases}
    redirects = runtime.get("redirects", [])
    hits = []
    for rec in redirects:
        case = copies.get(str(rec.get("redirect", "")).lower())
        hits.append({
            "path": rec.get("path"), "redirect": rec.get("redirect"),
            "valid_handle": bool(rec.get("valid")), "remote_size": rec.get("size"),
            "copy_size": str(case["copy_size"]) if case else None,
            "size_matches_copy": bool(case) and str(rec.get("size")) == str(case["copy_size"]),
        })
    proof_a = {
        "redirect_count": len(hits),
        "valid_handles": sum(1 for h in hits if h["valid_handle"]),
        "size_confirmed": sum(1 for h in hits if h["size_matches_copy"]),
        "bytes_read": runtime.get("bytes_read", 0),
        "read_calls": runtime.get("reads", 0),
        "hits": hits,
        "pass": bool(hits) and all(h["valid_handle"] and h["size_matches_copy"] for h in hits)
                and runtime.get("bytes_read", 0) > 0,
    }

    loads = runtime.get("loads", [])
    database = [x for x in loads if x["name"] == "load_database"]
    club_calls = runtime.get("census", {}).get("3", {}).get("calls", 0)
    diagnostics = runtime.get("diagnostics", [])
    fatal = [d for d in diagnostics if FATAL.search(d["text"])]
    proof_b = {
        "load_database_calls": len(database),
        "load_database_ok": bool(database) and all(x["ok"] for x in database),
        "club_objects": club_calls, "stock_club_rows": CLUB_ROWS,
        "club_count_matches": club_calls == CLUB_ROWS,
        "diagnostic_strings": len(diagnostics),
        "fatal_diagnostics": fatal,
        "pass": bool(database) and all(x["ok"] for x in database)
                and club_calls == CLUB_ROWS and not fatal,
    }

    scan = capture.get("sentinel_scan", {})
    object_hit = capture.get("slot2_probe", {}).get("club_680")
    text_in_object = bool(object_hit) and SENTINEL in (
        capture.get("slot2_probe", {}).get("club_680_dump") or "")
    proof_c = {
        "ascii_hits": scan.get("ascii", []), "utf16_hits": scan.get("utf16", []),
        "club_680_object": object_hit, "sentinel_in_object_dump": text_in_object,
        "pass": bool(scan.get("ascii") or scan.get("utf16") or text_in_object),
    }

    passed = proof_a["pass"] and proof_b["pass"] and proof_c["pass"]
    return {
        "L4": "PASS" if passed else 0,
        "A_redirect": proof_a, "B_zero_parse_errors": proof_b, "C_readback": proof_c,
        "verdict": "PASS" if passed else
                   ("BLOCKED_C" if proof_a["pass"] and proof_b["pass"] else "INCOMPLETE"),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--selftest", action="store_true",
                       help="rebuild and re-read the sentinel copies offline; never starts the editor")
    group.add_argument("--run", action="store_true",
                       help="rebuild copies, then verify them inside one isolated editor.exe")
    parser.add_argument("--timeout", type=float, default=60.0)
    parser.add_argument("--editor-arg", action="append", default=[])
    args = parser.parse_args(argv)
    if not 0 < args.timeout <= 600:
        parser.error("--timeout must be in (0, 600]")

    try:
        cases = [build(name, args.run) for name in ARCHIVES]
        print("offline round trip PASS: "
              + ", ".join(f"{c['archive']} {c['before']!r} -> {c['after']!r}" for c in cases),
              flush=True)
        if args.selftest:
            return 0

        static = preflight()
        editor_db = cfg.EDITOR_DIR / "shared" / "data" / "database" / "db" / "2700" / "2700_fm"
        redirects = []
        for case in cases:
            for base in (editor_db, cfg.DB_DIR):
                original = base / case["archive"]
                if original.is_file():
                    check(sha256(original.read_bytes()).hexdigest() == case["source_sha256"],
                          f"stock archive differs: {original}")
                    pair = (original, case["copy"])
                    if all(str(pair[0]) != str(x[0]) for x in redirects):
                        redirects.append(pair)
        capture = run_live(args.timeout, redirects, args.editor_arg)
        proof = evaluate(capture, cases)
        unchanged = all(sha256(cfg.dat_path(c["archive"]).read_bytes()).hexdigest()
                        == c["source_sha256"] for c in cases)
        evidence = proof | {
            "sentinel": SENTINEL, "cases": cases, "capture_status": capture.get("status"),
            "source_archives_unchanged": unchanged,
            "configured_redirects": [[str(a), str(b)] for a, b in redirects],
            "editor_sha256": static["sha256"],
            "pid": capture.get("pid"), "aslr_delta": capture.get("aslr_delta"),
            "runtime": capture.get("runtime", {}),
            "events": capture.get("events", [])[:200],
        }
        save_json(OUT / "l4_roundtrip_proof.json", evidence)
    except AssertionError as exc:
        print(f"validation: {exc}", file=sys.stderr)
        return 1
    except (OSError, ImportError, ValueError, KeyError, struct.error, fmf.ContainerError) as exc:
        print(f"fatal: {exc}", file=sys.stderr)
        return 2

    print(f"L4 = {proof['L4']} ({proof['verdict']}): "
          f"A={proof['A_redirect']['pass']} B={proof['B_zero_parse_errors']['pass']} "
          f"C={proof['C_readback']['pass']}")
    print(f"evidence: {OUT / 'l4_roundtrip_proof.json'}")
    return 0 if proof["L4"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
