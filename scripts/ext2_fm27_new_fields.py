#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ext2_fm27_new_fields - per-code adjudication of the FM27 field delta.

Input (read-only): ``fm27_vs_fm24_fields.json`` - 354 FM27-added codes, 2
type-changed codes (``Nfrp``, ``lpnd``), 56 removed codes.

For every code the script decides, with L3 evidence from the editor.exe
property handlers (``fourcc_mem_map.json``, 424 db:: classes):

  ``persisted``         - dispatched by a db:: property handler; the ledger row
                          carries class / table_type / mem_off / width / cite.
  ``people_db``         - dispatched only inside person-family classes
                          (PERSON_*/PLAYING_HISTORY/NON_PLAYING_HISTORY/...):
                          handover to EXT-1.
  ``computed_or_ui``    - appears in a handler but only as
                          confirmed_computed_or_ui / helper_computed /
                          delegated (no persistent slot).
  ``editor_ui``         - EDxx-family (FM24 t149 pattern): editor-UI layer only.
  ``rule_or_format``    - only referenced by format.fmf rule-group XML sources.
  ``not_in_editor``     - absent from every property handler (UI/rule layer).
  removed codes         - ``removed_verified`` when absent from all FM27
                          handlers, else ``removed_but_present`` (honest flag).

Deliverable: ``reports/ext2_fm27_new_fields.json``

Usage
-----
    py -V:3.12 -I -B scripts/ext2_fm27_new_fields.py --selftest
    py -V:3.12 -I -B scripts/ext2_fm27_new_fields.py --run

Exit codes: 0 = ok, 1 = selftest failure / incomplete, 2 = bad usage/fatal.
"""
from __future__ import annotations

import sys as _cfg_sys
from pathlib import Path as _cfg_pathlib

_cfg_sys.path.insert(0, str(_cfg_pathlib(__file__).resolve().parent))
import fm27_config as _cfg  # noqa: E402

import argparse
import json
import re
import sys
import time
from collections import Counter
from pathlib import Path

SCHEMA_VERSION = 1

OUTDIR = _cfg.SCRATCH_DIR / "ext2_l3_semantics" / "out"
FOURCC_MAP = OUTDIR / "fourcc_mem_map.json"
DIFF_FIELDS = Path(str(_cfg.FM27_VS_FM24_FIELDS))
SCHEMA_INDEX = Path(str(_cfg.FM27_SCHEMA_INDEX))
REPORT_OUT = _cfg.REPORTS_DIR / "ext2_fm27_new_fields.json"

PERSON_CLASSES_RE = re.compile(
    r"PERSON|PLAYING_HISTORY|NON_PLAYING_HISTORY|BASIC_PERSON|MANAGER|"
    r"STARTING_(LOAN|INJURY|CONFIDENCE|BAN|RETIREMENT|PERSON_HISTORY|"
    r"FUTURE_TRANSFER|DRAFT_TRANSFER|PAST_TRANSFER|PAST_TRADE|NEWGEN_PARAMETER|"
    r"MANAGER_HOF_RECORD|MEDIA_EXPECTATIONS|PLAYER_HAPPINESS|PLAYER_TYPE)|"
    r"HUMAN|USER")


def load_json(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def best_candidate(rec: dict, code: str):
    """Best (most-persistent) candidate across the class's candidate chain."""
    node = rec["fourccs"].get(code) or rec["fourccs"].get(code.upper()) \
        or rec["fourccs"].get(code.lower())
    if node is None:
        ci = {c.lower(): c for c in rec["fourccs"]}
        alt = ci.get(code.lower())
        if alt:
            node = rec["fourccs"][alt]
    if node is None:
        return None
    best = node
    n = node
    while n is not None:
        if n.get("access_kind") in ("direct_field", "bitfield", "subobj_deref",
                                    "resolved_via_helper"):
            best = n
            break
        n = n.get("alt")
    return best


def adjudicate(code: str, meta: dict, fmap_by_class: dict, all_codes: dict) -> dict:
    sources = meta.get("sources") or []
    only_rule = bool(sources) and all("rule group" in (s.get("file") or "") for s in sources)
    hits = []
    for cls, rec in sorted(fmap_by_class.items()):
        cand = best_candidate(rec, code)
        if cand is None:
            continue
        hits.append((cls, cand))
    if not hits:
        kind = "rule_or_format_only" if only_rule else "not_in_editor"
        return {"code": code, "verdict": kind,
                "note": ("only format.fmf rule-group sources" if only_rule else
                         "absent from all 424 editor property handlers"),
                "sources": [s.get("file") for s in sources][:4]}
    # rank: non-person class with persistent evidence > person > computed
    def rank(cls_cand):
        cls, cand = cls_cand
        pers = bool(PERSON_CLASSES_RE.search(cls))
        kind = cand.get("access_kind")
        persistent = kind in ("direct_field", "bitfield", "subobj_deref",
                              "resolved_via_helper")
        return (0 if (persistent and not pers) else
                1 if persistent else
                2 if not pers else 3, cls)
    hits.sort(key=rank)
    cls, cand = hits[0]
    kind = cand.get("access_kind")
    pers = bool(PERSON_CLASSES_RE.search(cls))
    if kind in ("direct_field", "bitfield", "subobj_deref", "resolved_via_helper"):
        verdict = "people_db" if pers else "persisted"
    elif kind in ("confirmed_computed_or_ui", "helper_computed", "delegated_or_empty"):
        verdict = "computed_or_ui" if not pers else "people_db_computed"
    else:
        verdict = "not_in_editor"
    return {
        "code": code,
        "verdict": verdict,
        "class": cls,
        "table_type": rec.get("table_type"),
        "mem_off": cand.get("primary_off"),
        "width": cand.get("width"),
        "c_type": cand.get("c_type"),
        "access_kind": kind,
        "offset_space": cand.get("offset_space"),
        "cite": f"{cand.get('func_va')}:{cand.get('line_no')}",
        "fm27_name": (meta.get("names") or meta.get("name")),
        "fm27_types": meta.get("types") or meta.get("type"),
        "other_hits": [
            {"class": c, "access_kind": (cc or {}).get("access_kind"),
             "mem_off": (cc or {}).get("primary_off")}
            for c, cc in hits[1:5]
        ],
    }


def run() -> int:
    t0 = time.time()
    diff = load_json(DIFF_FIELDS)
    si = load_json(SCHEMA_INDEX)
    fmap = load_json(FOURCC_MAP)
    fmap_by_class = {rec["class"]: rec for rec in fmap["tables"]}
    all_codes = {}
    for rec in fmap["tables"]:
        for code, cand in rec["fourccs"].items():
            all_codes.setdefault(code, []).append(rec["class"])

    rows = []
    totals = Counter()
    sections = (
        ("added", diff.get("added") or []),
        ("type_changed", diff.get("same_code_type_changed") or []),
        ("removed", diff.get("removed") or []),
    )
    for section, items in sections:
        for meta in items:
            code = meta.get("code") or meta.get("fm27_code") or meta.get("fm24_code")
            if not code:
                continue
            if section == "removed":
                present = [c for c in all_codes.get(code, [])]
                if not present:
                    row = {"code": code, "verdict": "removed_verified",
                           "note": "absent from every FM27 property handler (FM27 removed)",
                           "fm24_sources": [s.get("file") for s in meta.get("sources") or []][:4]}
                else:
                    row = {"code": code, "verdict": "removed_but_present",
                           "note": "still dispatched by FM27 handlers (kept internally)",
                           "classes": present[:6],
                           "fm27_cite": best_candidate(fmap_by_class[present[0]], code)
                           and f"{best_candidate(fmap_by_class[present[0]], code).get('func_va')}"}
            else:
                row = adjudicate(code, meta, fmap_by_class, all_codes)
            row["section"] = section
            totals[row["verdict"]] += 1
            rows.append(row)

    # type-changed pair detail (Nfrp, lpnd)
    tc = [r for r in rows if r["section"] == "type_changed"]
    doc = {
        "status": "complete",
        "schema_version": SCHEMA_VERSION,
        "summary": {
            "added": len(diff.get("added") or []),
            "type_changed": len(diff.get("same_code_type_changed") or []),
            "removed": len(diff.get("removed") or []),
            "verdicts": dict(sorted(totals.items())),
            "type_changed_rows": tc,
        },
        "rows": rows,
        "generated_by": "ext2_fm27_new_fields",
        "elapsed_sec": round(time.time() - t0, 1),
    }
    REPORT_OUT.parent.mkdir(parents=True, exist_ok=True)
    REPORT_OUT.write_text(json.dumps(doc, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"[newfields] rows={len(rows)} verdicts={dict(totals)} -> {REPORT_OUT}")
    required = {"added", "type_changed", "removed"}
    if len(rows) != sum(len(x[1]) for x in sections):
        print("[newfields] FAIL row count mismatch")
        return 1
    if not required.issubset(set(x[0] for x in sections)):
        return 1
    return 0


def selftest() -> int:
    ok = True
    for p in (DIFF_FIELDS, SCHEMA_INDEX, FOURCC_MAP):
        if not p.is_file():
            print(f"FAIL missing {p}")
            ok = False
    if ok:
        diff = load_json(DIFF_FIELDS)
        if len(diff.get("added") or []) != 354:
            print(f"FAIL added {len(diff.get('added') or [])} != 354")
            ok = False
        if len(diff.get("same_code_type_changed") or []) != 2:
            print("FAIL type-changed != 2")
            ok = False
        codes = [x["code"] for x in diff.get("same_code_type_changed") or []]
        if set(codes) != {"Nfrp", "lpnd"}:
            print(f"FAIL type-changed codes {codes}")
            ok = False
        fmap = load_json(FOURCC_MAP)
        if fmap["table_count"] < 200:
            print("FAIL fourcc map too small")
            ok = False
    print("SELFTEST", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="FM27 354-new-field adjudication.")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--run", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    if args.run:
        return run()
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
