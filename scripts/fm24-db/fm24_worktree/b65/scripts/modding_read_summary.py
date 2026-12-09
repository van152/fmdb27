#!/usr/bin/env python3
"""Read-only structural reader for FM24 database summary.dat.

Identity (established 2025-11, see reports/dbdat_decode/summary_dat.json):
summary.dat is the FM24 Editor "database summary" (editor.exe
..../code/database_summary.cpp), written as a tad. v3569 wrapper whose file
name is built as "summary" + ".dat" with tag "NULL". It is NOT a table-schema
or row-count summary of client_db/server_db.

Verified layout
---------------
header   8B   03 01 "tad." f1 0d          (same wrapper family as other .dat)
section1 36B  u32 count=7, u32 x7 = 1..7 (written by the editor's
             "write id vector" routine 0x140ff3840: write(count,4) +
             write(id,4) per element)
block2   33B  five u32 (251, 3, 1280, 156928, 256) + 13B fragment; semantics
             unresolved (not table row counts - see report)
stream   ..   records separated by "ff ff ff ff" + type byte 03:
             standard:  [u32 id][13B payload] (53,742x)
             extended:  payload12 + 9x00 + u32 count + u32 base(103,0xx
                        ordinal) + count x 8-byte (A,B) pairs; B strictly
                        increasing entity ids, A in a consecutive club-block
                        range (12,040,2xx) or -1; a chained record may follow
             the u32 id column is almost increasing across the whole stream
tail     ..   final section: 250, id 82,082,540, flags, long ascending id
             array (club-block ids + 2,000,000,0xx range), then
             (float32, u32) pairs terminated by -1.

Everything not proven is emitted as raw bytes with an explicit "unresolved"
marker. The tool is read-only; --output must stay inside the workspace.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = Path(
    "<steam-lib>/steamapps/common/Football Manager 2024/data/database/db/2430/2430_fm/summary.dat"
)
TAD_HEADER = bytes.fromhex("03017461642ef10d")
SEP = b"\xff\xff\xff\xff\x03"

# club-block observation for the pair-array "A" column (see report)
A_BLOCK_MIN, A_BLOCK_MAX = 12_040_206, 12_040_254
BASE_MIN, BASE_MAX = 103_000, 110_000


def u32(buf: bytes, off: int) -> int:
    return struct.unpack_from("<I", buf, off)[0]


def parse(path: Path) -> dict:
    data = path.read_bytes()
    n = len(data)
    out: dict = {
        "source": str(path),
        "file_size": n,
        "sha256": hashlib.sha256(data).hexdigest(),
        "tad_header_hex": data[:8].hex(),
        "tad_header_ok": data[:8] == TAD_HEADER,
    }
    if not out["tad_header_ok"]:
        out["error"] = "not a tad. v3569 wrapper"
        return out

    # --- section 1: id vector -------------------------------------------
    count = u32(data, 8)
    ids = [u32(data, 12 + 4 * i) for i in range(count)] if count < 4096 else []
    end = 12 + 4 * count
    out["section1"] = {
        "offset": 8,
        "count": count,
        "ids": ids,
        "end_offset": end,
        "interpretation": "u32 id vector written by editor routine 0x140ff3840; ids observed 1..7",
    }

    # --- block2: unresolved header values -------------------------------
    frag = data[end : end + 33]
    out["block2_unresolved"] = {
        "offset": end,
        "size": 33,
        "u32_values": [u32(frag, 4 * i) for i in range(5)],
        "fragment_hex_13": frag[20:].hex(" "),
        "note": "251/3/1280/156928/256 match no client_db table row count; meaning unresolved",
    }

    # --- record stream ---------------------------------------------------
    pos = end + 33
    sep_positions = []
    i = data.find(SEP, pos)
    while i != -1:
        sep_positions.append(i)
        i = data.find(SEP, i + 1)
    # keep only seps before the tail: the tail begins after the last record;
    # the last sep in the file precedes the tail section (records 0x49..last sep)
    stream_end = sep_positions[-1] + 5 if sep_positions else n
    bodies = []
    for k, sp in enumerate(sep_positions[:-1] if sep_positions else []):
        body_end = sep_positions[k + 1]
        bodies.append((sp + 5, data[sp + 5 : body_end]))
    # the block after the final separator is the closing section (analyze_tail),
    # not a normal record

    records = []
    id_prev = None
    id_monotone = True
    ext_count = 0
    bases = []
    for k, (off, body) in enumerate(bodies):
        if len(body) < 17:
            records.append({"offset": off, "raw_hex": body.hex(" "), "kind": "short"})
            continue
        rid = u32(body, 0)
        if id_prev is not None and rid < id_prev:
            id_monotone = False
        id_prev = rid
        rec = {"offset": off, "id": rid, "payload13_hex": body[4:17].hex(" ")}
        payload = body[4:17]
        rec["payload_fields"] = {
            "b0": payload[0],
            "b1": payload[1],
            "b2": payload[2],
            "b3": payload[3],
            "b4": payload[4],
            "b5": payload[5],
            "u16_6": struct.unpack_from("<H", payload, 6)[0],
            "u16_8": struct.unpack_from("<H", payload, 8)[0],
            "u16_10": struct.unpack_from("<H", payload, 10)[0],
            "b12": payload[12],
        }
        # extended layout: payload13 ends at 17; 9 zero bytes 17..24; count@25; base@29
        if (
            len(body) >= 37
            and body[17:25] == b"\x00" * 8
            and BASE_MIN <= u32(body, 29) <= BASE_MAX
        ):
            ext_count += 1
            cnt, base = u32(body, 25), u32(body, 29)
            bases.append(base)
            avail = (len(body) - 33) // 8
            npairs = min(cnt, avail)
            pairs = []
            a_in_block = 0
            a_minus1 = 0
            b_sorted = True
            prev_b = None
            for j in range(npairs):
                a, b = struct.unpack_from("<II", body, 33 + 8 * j)
                if a == 0xFFFFFFFF:
                    a_minus1 += 1
                elif A_BLOCK_MIN <= a <= A_BLOCK_MAX:
                    a_in_block += 1
                if prev_b is not None and b <= prev_b:
                    b_sorted = False
                prev_b = b
                if j < 3 or j >= npairs - 2:
                    pairs.append([a, b])
                elif j == 3:
                    pairs.append("...")
            rec["extended"] = {
                "count_field": cnt,
                "base_ordinal": base,
                "pairs_available": avail,
                "pairs_parsed": npairs,
                "count_minus_pairs": cnt - npairs,
                "A_in_club_block": a_in_block,
                "A_minus1": a_minus1,
                "B_strictly_increasing_within_parsed": b_sorted,
                "pairs_first_last": pairs,
                "note": "count_field vs parsed pairs differ by 0/+1 (first-pair A=-1) or more; exact rule unresolved",
            }
        records.append(rec)

    out["record_stream"] = {
        "start_offset": pos,
        "separator_count": len(sep_positions),
        "record_count": len(records),
        "final_block_is_closing_section": True,
        "extended_records": ext_count,
        "id_column_strictly_increasing": id_monotone,
        "base_ordinals": {
            "count": len(bases),
            "min": min(bases) if bases else None,
            "max": max(bases) if bases else None,
        },
        "records_sample": records[:6] + records[-3:],
        "records_full_ref": "use --records-full to dump every record",
    }
    out["tail"] = analyze_tail(data, sep_positions[-1] + 5 if sep_positions else n)

    consumed = {
        "tad_header": 8,
        "section1": end - 8,
        "block2": 33,
        "record_stream": stream_end - (end + 33),
        "tail": n - stream_end,
    }
    out["byte_accounting"] = {
        "regions": consumed,
        "sum": sum(consumed.values()),
        "file_size": n,
        "fully_consumed": sum(consumed.values()) == n,
    }
    return out


def analyze_tail(data: bytes, start: int) -> dict:
    """Tail = final block: head (40B) + {count}{ascending ids} sub-lists +
    (u32, float32) pairs + u32 -1 terminator."""
    tail = data[start:]
    n = len(tail)
    res: dict = {"start_offset": start, "size": n}
    if n < 8:
        return res
    res["head"] = {
        "u32_0": u32(tail, 0),
        "u32_1": u32(tail, 4),
        "u32_2_9_hex": tail[8:40].hex(" "),
        "note": "u32_0=250 observed; u32_1=82,082,540; exact head field roles unresolved",
    }
    # {count}{ascending ids} sub-lists from offset 40
    sub = []
    p = 40
    while p + 4 <= n - 4:
        c = u32(tail, p)
        if c == 0 or c > 100000 or p + 4 + 4 * c > n - 4:
            break
        ids = [u32(tail, p + 4 + 4 * j) for j in range(c)]
        asc = all(b > a for a, b in zip(ids, ids[1:]))
        if not asc:
            break  # not an id list; the (u32, float) pairs region starts here
        sub.append({
            "offset": start + p,
            "count": c,
            "ids_ascending": asc,
            "ids_min": min(ids) if ids else None,
            "ids_max": max(ids) if ids else None,
            "ids_sample": ids[:6] + (["..."] + ids[-4:] if len(ids) > 10 else []),
        })
        p += 4 + 4 * c
    res["id_sub_lists"] = sub
    # (u32, float32) pairs region up to the final -1 terminator
    pairs = []
    q = p
    while q + 8 <= n - 4:
        v = u32(tail, q)
        f = struct.unpack_from("<f", tail, q + 4)[0]
        if v >= 1000 or not (1e-8 < abs(f) < 1e9):
            break
        pairs.append([v, round(f, 4)])
        q += 8
    res["u32_float_pairs"] = {
        "region_offset": start + p,
        "clean_alignment": q == n - 4,
        "pair_count": len(pairs),
        "u32_column_min": min((x[0] for x in pairs), default=None),
        "u32_column_max": max((x[0] for x in pairs), default=None),
        "u32_column_missing": (
            [x for x in range(min(x[0] for x in pairs), max(x[0] for x in pairs) + 1)
             if x not in {y[0] for y in pairs}]
            if pairs else []
        ),
        "first_pairs": pairs[:6],
        "last_pairs": pairs[-4:],
        "terminated_by_minus1": tail[-4:] == b"\xff\xff\xff\xff",
        "note": "(u32 0..64 age-like, float32) pairs; exact semantics unresolved",
    }
    if p < n - 4 and not pairs:
        res["unresolved_gap_hex"] = tail[p:min(p + 64, n - 4)].hex(" ")
    return res


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--source", default=str(DEFAULT_SOURCE), help="summary.dat path (read-only)")
    ap.add_argument("--output", default=None, help="JSON output path (must be inside workspace)")
    ap.add_argument("--records-full", action="store_true", help="dump every record into the JSON")
    args = ap.parse_args()

    src = Path(args.source)
    if not src.is_file():
        print(f"source not found: {src}", file=sys.stderr)
        return 2
    report = parse(src)
    if args.records_full:
        # rebuild with full records (parse again keeping all)
        data = src.read_bytes()
        sep_positions = []
        i = data.find(SEP, 8)
        while i != -1:
            sep_positions.append(i)
            i = data.find(SEP, i + 1)
        # reuse parse() logic by temporarily reducing output filtering is complex;
        # simple approach: re-run parse and patch sample via full rebuild below
        report_full = parse(src)
        report_full["record_stream"]["records_sample"] = None
        report_full["record_stream"]["records"] = _all_records(data, sep_positions)
        report = report_full

    if args.output:
        out = Path(args.output)
        resolved = out.resolve()
        root = ROOT.resolve()
        if root not in resolved.parents:
            print("--output must stay inside the workspace", file=sys.stderr)
            return 3
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, indent=1), encoding="utf-8")
        print(f"wrote {out}")
    else:
        print(json.dumps(report, indent=1)[:4000])
    return 0


def _all_records(data: bytes, sep_positions: list[int]) -> list[dict]:
    """Full record dump (ids + payload hex + extended arrays).

    The block after the final separator is the closing section, not a record.
    """
    records = []
    for k, sp in enumerate(sep_positions[:-1] if sep_positions else []):
        body = data[sp + 5 : sep_positions[k + 1]]
        if len(body) < 17:
            records.append({"offset": sp + 5, "raw_hex": body.hex(" "), "kind": "short"})
            continue
        rid = u32(body, 0)
        rec = {"offset": sp + 5, "id": rid, "payload13_hex": body[4:17].hex(" ")}
        if len(body) >= 37 and body[17:25] == b"\x00" * 8 and BASE_MIN <= u32(body, 29) <= BASE_MAX:
            cnt, base = u32(body, 25), u32(body, 29)
            avail = (len(body) - 33) // 8
            rec["extended"] = {
                "count_field": cnt,
                "base_ordinal": base,
                "pairs_available": avail,
            }
        records.append(rec)
    return records


if __name__ == "__main__":
    raise SystemExit(main())
