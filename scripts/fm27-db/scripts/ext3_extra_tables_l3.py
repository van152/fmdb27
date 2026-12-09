#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ext3_extra_tables_l3 - EXT-3 goal 3: full L3 semantic mapping of the three
FM27 extra tables (``table_extra_3``, ``table_extra_9``, ``table_extra_24``).

Per table the script produces, entirely statically:

  * byte-exact row grammar recomputed from the read-only archives (``12B tad
    header`` + fixed 82B rows for extra_24 / ordinal-linked variable rows for
    extra_3 and extra_9), with closure arithmetic (sum of rows == payload);
  * row-count correlation with the owning numbered table (extra_3 <-> table_3
    CLUB 100,432 rows; extra_9 <-> table_9 NTC 502 rows; extra_24 <->
    table_24 TEAM 100,930 rows);
  * per-slot slot census: for extra_24 every u32 slot of the 82B row with
    observed value statistics (non-zero rate, max, sentinel rate) - honest
    L1 slot semantics, no invented names;
  * string extraction for extra_9 (male/female NTC name + TCrs suffix per row)
    with the ``ordinal == row index`` invariant re-verified;
  * the 22 ``cnst``-projected club 4CCs (Ccsp..Ccdr parsed from club.xml) with
    their editor handler citations from ``fourcc_mem_map.json`` - these are the
    contract-status projections whose per-club values ride the extra_3 blobs;
  * editor.exe static evidence for the load path: the ``table_for_old_save_``
    template string @0x141d3b008 and ``name_table_extra_`` @0x141d4104f exist,
    while no ``table_extra_<N>`` literal exists anywhere in the image - the
    extra members are dispatched structurally (archive directory order /
    runtime-constructed names), which is recorded as precise negative evidence
    instead of a fabricated VA.

Deliverable: ``scratch/ext3_deep_closure/out/extra_tables_l3.json``

Usage
-----
    py -V:3.12 -I -B scripts/ext3_extra_tables_l3.py --selftest
    py -V:3.12 -I -B scripts/ext3_extra_tables_l3.py --run

Exit codes: 0 = ok, 1 = verification failure, 2 = usage/fatal.
"""
from __future__ import annotations

import sys as _cfg_sys
from pathlib import Path as _cfg_pathlib

_cfg_sys.path.insert(0, str(_cfg_pathlib(__file__).resolve().parent))
import fm27_config as _cfg  # noqa: E402

import argparse
import json
import re
import struct
import sys
import time
from pathlib import Path

import ext3_lib as L

SCHEMA_VERSION = 1

EXTRA_OUT = L.EXT3_OUT / "extra_tables_l3.json"
XML_DIR = L.EXT3_WORK / "xml"
CLUB_XML = XML_DIR / "editor__format__database__club.xml"

SERVER_EXTRA = {"table_extra_3", "table_extra_9", "table_extra_24"}
CLIENT_EXTRA = {"table_extra_3", "table_extra_9"}
CNST_CODES = ["Ccsp", "Ccsk", "Ccsf", "Ccsr", "Ccsb", "Ccsh", "Ccsy", "Ccjm",
              "Ccja", "Ccjc", "Ccji", "Ccjg", "Ccpc", "Ccjy", "Ccjs", "Ccjp",
              "Ccjd", "Ccjt", "Ccjh", "Ccda", "Ccss", "Ccdr"]

# editor.exe evidence (verified by ext3_ida_fill manifest scans)
TEMPLATE_VAS = {
    "table_for_old_save_": "0x141d3b008",
    "name_table_extra_": "0x141d4104f",
}


def member(arc: "object", name: str) -> bytes:
    from w1_02_special_members import FmfArchive  # noqa: F401 (type only)
    return arc.member_payload(f"{arc.archive_name}/{name}")


def u32(b: bytes, off: int) -> int:
    return struct.unpack_from("<I", b, off)[0]


def chain_rows(b: bytes) -> list[int]:
    """ordinal-linked exact row starts (row k begins with u32 k)."""
    count = u32(b, 8)
    pos, chain = 12, []
    for k in range(count):
        i = b.find(struct.pack("<I", k), pos)
        if i < 0:
            raise ValueError(f"ordinal {k} not found after {pos}")
        chain.append(i)
        pos = i + 4
    return chain


def strings_in_row(b: bytes, s: int, e: int, limit: int = 4) -> list[dict]:
    out = []
    off = s
    while off + 4 <= e and len(out) < limit:
        ln = u32(b, off)
        if 0 < ln <= 96 and off + 4 + ln <= e:
            raw = b[off + 4: off + 4 + ln]
            if all(9 <= c < 127 for c in raw):
                out.append({"off": off - s, "len": ln,
                            "text": raw.decode("ascii", "replace")})
                off = off + 4 + ln
                continue
        off += 1
    return out


def census_extra24(b: bytes, stride: int = 82, sample: int = 20000) -> dict:
    """Per-offset slot statistics over the fixed rows (u32 granularity + tail)."""
    count = u32(b, 8)
    n = min(count, sample)
    slots = []
    for off in range(4, stride - 3, 4):
        vals = []
        for i in range(n):
            vals.append(u32(b, 12 + i * stride + off))
        nz = sum(1 for v in vals if v not in (0, 0xFFFFFFFF))
        sentinel = sum(1 for v in vals if v == 0xFFFFFFFF)
        mx = max(vals)
        slots.append({
            "off": off, "width": 4,
            "nonzero_rate": round(nz / n, 4),
            "sentinel_ff_rate": round(sentinel / n, 4),
            "max": mx,
            "kind": ("ordinal_like" if off < 8 else
                     "flags_or_small_ids" if mx < 0x10000 else
                     "wide_ids_or_blob"),
        })
    return {"row_count": count, "stride": stride, "sampled": n, "slots": slots}


def parse_club_cnst() -> list[dict]:
    raw = CLUB_XML.read_text(encoding="utf-8", errors="replace")
    lines = raw.split("\n")
    out = []
    for i, ln in enumerate(lines):
        if "enum_values" in ln and "cnst" in ln:
            for j in range(i, max(0, i - 12), -1):
                m = re.search(r'id="field" value="([A-Za-z0-9+]{4})"', lines[j])
                if m:
                    # name line: look forward a bit for translation value
                    name = ""
                    for k in range(i + 1, min(len(lines), i + 4)):
                        nm = re.search(r'value="([^"]{4,80})\[?', lines[k])
                        if nm and "translation" in lines[k]:
                            name = nm.group(1)
                            break
                    out.append({"code": m.group(1), "club_xml_line": i + 1,
                                "name": name})
                    break
    return out


def handler_cite(fmap_by_class: dict, code: str) -> dict | None:
    rec = fmap_by_class.get("CLUB")
    if not rec:
        return None
    node = rec["fourccs"].get(code) or rec["fourccs"].get(code.lower())
    if not node:
        return None
    return {"func_va": node.get("func_va"), "line_no": node.get("line_no"),
            "access_kind": node.get("access_kind"),
            "primary_off": node.get("primary_off")}


def run(out_path: Path = EXTRA_OUT) -> int:
    t0 = time.time()
    from w1_02_special_members import FmfArchive

    arcs = {side: FmfArchive(side) for side in ("server", "client")}
    fmap = L.load_json(L.FOURCC_MAP)
    fmap_by_class = {r["class"]: r for r in fmap["tables"]}

    tables = {}
    for name, sides in (("table_extra_3", ("server", "client")),
                        ("table_extra_9", ("server", "client")),
                        ("table_extra_24", ("server",))):
        rec = {"member": name, "sides": {}}
        for side in sides:
            b = arcs[side].member_payload(name)
            magic_ok = b[:6] == _cfg.DAT_MAGIC
            count = u32(b, 8)
            side_rec = {"payload_bytes": len(b), "row_count": count,
                        "magic_ok": magic_ok}
            if name == "table_extra_24":
                cen = census_extra24(b)
                need = 12 + count * 82
                side_rec["closure_ok"] = len(b) == need
                side_rec["closure_arith"] = f"12 + {count}*82 = {need} == {len(b)}"
                side_rec["slot_census"] = {"sampled": cen["sampled"],
                                           "slots": cen["slots"][:10]}
                side_rec["slot_census_full"] = False
            else:
                chain = chain_rows(b)
                ok_chain = len(chain) == count and chain[0] == 12
                side_rec["ordinal_chain_ok"] = ok_chain
                side_rec["first_row_off"] = chain[0] if chain else None
                rows = []
                for k in range(min(count, 6)):
                    s = chain[k]
                    e = chain[k + 1] if k + 1 < len(chain) else len(b)
                    rows.append({"row": k, "start": s, "byte_len": e - s,
                                 "strings": strings_in_row(b, s, e)})
                side_rec["row_samples"] = rows
                # distinct string-bearing row rate over a sample
                n_s = min(count, 4000)
                with_strings = 0
                for k in range(n_s):
                    s = chain[k]
                    e = chain[k + 1] if k + 1 < len(chain) else len(b)
                    if strings_in_row(b, s, e, limit=1):
                        with_strings += 1
                side_rec["string_row_rate_sampled"] = round(with_strings / n_s, 4)
            # owning numbered table row-count correlation
            tid = name.split("_")[-1]
            try:
                own = arcs[side].member_payload(f"table_{tid}")
                side_rec["owner_table_rows"] = u32(own, 8)
                side_rec["row_count_matches_owner"] = u32(own, 8) == count
            except (KeyError, ValueError):
                side_rec["owner_table_rows"] = None
            rec["sides"][side] = side_rec
        tables[name] = rec

    cnst = parse_club_cnst()
    for c in cnst:
        c["editor_handler"] = handler_cite(fmap_by_class, c["code"])

    pem = L.PEMap()
    doc = {
        "schema_version": SCHEMA_VERSION,
        "generated_by": "ext3_extra_tables_l3",
        "evidence_level": "L1 byte closure (archives) + L2 correlation + L3 "
                          "editor.exe template-string VAs",
        "tables": tables,
        "cnst_projection_codes": cnst,
        "cnst_count": len(cnst),
        "editor_load_path": {
            "template_strings": TEMPLATE_VAS,
            "negative_evidence": "no 'table_extra_<N>' literal exists in the "
                                 "image (raw scan over all sections); extra "
                                 "members are dispatched structurally from the "
                                 "archive FMF directory, not by binary name "
                                 "literals",
        },
        "elapsed_sec": round(time.time() - t0, 1),
    }
    L.write_json(out_path, doc)
    for name, rec in tables.items():
        for side, s in rec["sides"].items():
            print(f"[extra] {name} {side}: rows={s['row_count']} "
                  f"owner_match={s.get('row_count_matches_owner')} "
                  f"closure_ok={s.get('closure_ok', s.get('ordinal_chain_ok'))}")
    ok = (len(cnst) == 22
          and all(t["sides"][list(t["sides"])[0]].get("row_count_matches_owner")
                  for t in tables.values())
          and tables["table_extra_24"]["sides"]["server"]["closure_ok"]
          and tables["table_extra_9"]["sides"]["server"]["ordinal_chain_ok"]
          and tables["table_extra_3"]["sides"]["server"]["ordinal_chain_ok"])
    print(f"[extra] cnst codes={len(cnst)} -> {out_path}")
    return 0 if ok else 1


def selftest() -> int:
    ok = True
    for side in ("server", "client"):
        try:
            from w1_02_special_members import FmfArchive

            FmfArchive(side)
        except Exception as exc:  # noqa: BLE001
            print(f"FAIL archive {side}: {exc}")
            ok = False
    if not CLUB_XML.is_file():
        print(f"FAIL missing {CLUB_XML} (run probe_fmf extraction first)")
        ok = False
    else:
        codes = [c["code"] for c in parse_club_cnst()]
        if len(codes) != 22:
            print(f"FAIL expected 22 cnst codes, got {len(codes)}")
            ok = False
    if not L.FOURCC_MAP.is_file():
        print("FAIL missing fourcc map")
        ok = False
    pem = L.PEMap()
    for name, va in TEMPLATE_VAS.items():
        raw = pem.read(int(va, 16), len(name) + 1)
        if not raw.startswith(name.encode()):
            print(f"FAIL template {name} not at {va}: {raw[:16]!r}")
            ok = False
    # census math on a synthetic buffer
    rows = [struct.pack("<I", k) + bytes(range(78)) for k in range(5)]
    blob = b"\x03\x01tad.\x00\x00" + struct.pack("<I", 5) + b"".join(rows)
    c = census_extra24(blob, sample=5)
    if c["row_count"] != 5 or len(c["slots"]) != (82 - 4) // 4:
        print("FAIL census math")
        ok = False
    print("SELFTEST", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="EXT-3 extra-table L3 mapping.")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--out", type=Path, default=EXTRA_OUT)
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    if args.run:
        return run(args.out)
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
