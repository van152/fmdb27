"""Build a sentinel patch on a *named* CLUB row (default DBID 680) and verify offline."""
from __future__ import annotations

import argparse
import json
import struct
import sys
from copy import deepcopy
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))

import w2_02_containers as fmf  # noqa: E402
import w3_01_table_roundtrip as codec  # noqa: E402
import fm27_config as cfg  # noqa: E402

TABLE = 3
SENTINEL = "FM27_L4_VERIFIED_CLUB"


def members(archive):
    return {x["path"]: x for x in archive.members}


def repack(stock, target, edited):
    tree = deepcopy(stock.tree)
    body = bytearray()
    cursor = 0
    for entry in fmf.flatten_files(tree):
        frame = stock.member_frame(entry)
        if entry["offset"] != cursor or len(frame) != entry["packed_size"]:
            raise SystemExit(f"{stock.name}: member coverage gap")
        cursor += len(frame)
        entry["offset"] = len(body)
        if entry["path"] == target:
            frame = fmf.compress_frame(edited)
            entry["size"] = len(edited)
            entry["packed_size"] = len(frame)
        body.extend(frame)
    if stock.base + cursor != stock.toc:
        raise SystemExit(f"{stock.name}: uncovered member bytes")
    directory = fmf.serialize_directory_tree(tree)
    dir_frame = (stock.raw[stock.toc + 9:] if directory == stock.dir_raw
                 else fmf.compress_frame(directory))
    return (stock.raw[:21] + struct.pack("<Q", stock.base + len(body) - 21) +
            stock.raw[29:stock.base] + body + cfg.FMF_MAGIC + dir_frame)


def patch_archive(archive_name, dbid, field_key, sentinel, out_dir, write,
                  num_key=None, num_value=None):
    source = cfg.dat_path(f"{archive_name}_db.dat")
    raw = source.read_bytes()
    stock = fmf.FmfArchive(raw, archive_name)
    mem = members(stock)
    target = next(p for p in mem if p.rsplit("/", 1)[-1] == "table_3.dat")
    payload = stock.member_payload(mem[target])

    head, rows, foot = codec.decode_table(archive_name, TABLE, payload)
    kept, hit = [], None
    for r in rows:
        if r["dbid"] == dbid:
            hit = r
            kept.append(r)
        else:
            kept.append(r)
    if hit is None:
        raise SystemExit(f"{archive_name}: dbid {dbid} not found")
    fs = codec.fields_at(codec.w2._archive(archive_name), TABLE, payload, hit)
    before = next(v for k, _o, v, op in fs if k == field_key and op == "s")
    off = hit["offset"] + next(o for k, o, _v, op in fs if k == field_key and op == "s")

    old_field = struct.pack("<I", len(before.encode())) + before.encode()
    new_field = struct.pack("<I", len(sentinel.encode())) + sentinel.encode()
    if payload[off:off + len(old_field)] != old_field:
        raise SystemExit(f"{archive_name}: field bytes mismatch at {off}")

    edited_rows = []
    for r in kept:
        if r is hit:
            fields = r["fields"] | {field_key: sentinel}
            if num_key is not None:
                fields = fields | {num_key: num_value}
            edited_rows.append(dict(r, fields=fields))
        else:
            edited_rows.append(r)
    edited = codec.encode_table(archive_name, TABLE, head, iter(edited_rows), foot)

    # Field-level equivalence: only the intended fields may differ.
    _h2, rows_edit, _f2 = codec.decode_table(archive_name, TABLE, edited)
    patched = {field_key} | ({num_key} if num_key is not None else set())
    check_count = 0
    for before_row, after_row in zip(kept, rows_edit, strict=True):
        if any(before_row[k] != after_row[k] for k in ("ordinal", "flag", "dbid", "uid")):
            raise SystemExit(f"{archive_name}: row identity changed at {before_row['ordinal']}")
        if before_row is hit:
            for k in before_row["fields"]:
                if k in patched:
                    continue
                if before_row["fields"][k] != after_row["fields"][k]:
                    raise SystemExit(f"{archive_name}: unintended field {k} changed")
            check_count += 1
        elif before_row["fields"] != after_row["fields"]:
            raise SystemExit(f"{archive_name}: unrelated row changed")
    if check_count != 1:
        raise SystemExit(f"{archive_name}: target row not verified")

    packed = repack(stock, target, edited)
    path = out_dir / source.name
    if write:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(packed)

    # Offline re-read from the packed container.
    back_arc = fmf.FmfArchive(path.read_bytes() if path.exists() else packed, archive_name)
    back_mem = members(back_arc)
    back = back_arc.member_payload(back_mem[target])
    _h, rows2, _f = codec.decode_table(archive_name, TABLE, back)
    got = None
    for r in rows2:
        if r["dbid"] == dbid:
            got = next(v for k, _o, v, op in
                       codec.fields_at(codec.w2._archive(archive_name), TABLE, back, r)
                       if k == field_key and op == "s")
            break
    num_back = None
    if num_key is not None:
        for r in rows2:
            if r["dbid"] == dbid:
                num_back = next(v for k, _o, _w, v in
                                codec.fields_at(codec.w2._archive(archive_name), TABLE, back, r)
                                if k == num_key)
                break
    return dict(archive=source.name, num_key=list(num_key) if num_key else None,
                num_before=None, num_after=num_back, num_match=num_back == num_value,
                dbid=dbid, field=list(field_key), before=before,
                after=got, offline_match=got == sentinel, copy=str(path) if path.is_file() else None,
                stock_sha256=sha256(raw).hexdigest(),
                copy_sha256=sha256(packed).hexdigest(),
                old_payload_sha256=sha256(payload).hexdigest(),
                new_payload_sha256=sha256(back).hexdigest(),
                byte_delta=len(back) - len(payload), row_ordinal=hit["ordinal"])


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dbid", type=int, default=680)
    p.add_argument("--write", action="store_true")
    p.add_argument("--out", default=None)
    p.add_argument("--num-field", default=None, help="comma separated field path, e.g. 10")
    p.add_argument("--num-value", type=int, default=None)
    args = p.parse_args(argv)
    out = Path(args.out) if args.out else cfg.SCRATCH_DIR / "w3_02_frida_l4" / "mutated_db_mu"
    nk = tuple(int(x) for x in args.num_field.split(",")) if args.num_field else None
    res = [patch_archive(a, args.dbid, (6,), SENTINEL, out, args.write, nk, args.num_value)
           for a in ("server", "client")]
    print(json.dumps({"sentinel": SENTINEL, "cases": res}, indent=1, ensure_ascii=False))
    return 0 if all(r["offline_match"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
