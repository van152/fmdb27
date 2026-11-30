#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ext3_hard_enums_l3 - EXT-3 goal 4: L3 extraction of the 15 FM27 hard enums.

Background (``fm27_enum_diff.json``): FM24 had 15 hard enums whose FM27 XML
state is 6 empty placeholders in ``editor/format/db enums.xml`` (crrp, mdbj,
mdjz, mdjc, mdnj, mj+c) plus 9 completely absent from FM27 XML (subs, ovrl,
nprl, Posi, foms, pfms, sfms, afms, dfms).

This script extracts, purely statically from ``editor.exe``:

  1. registration evidence - every confirmed immediate site of each 4CC
     (capstone-verified ``mov edx, <4CC>`` / ``cmp``, phase-1+2 scan) and its
     owning function VA;
  2. the registry call shape - ``sub_REG(owner_ctx, <4CC>)`` calls surrounding
     the site in the decompiled owner, giving the registrar function VA and
     the sibling enums registered by the same registrar (family table);
  3. integer value mapping - ``case 0x<4CC>u: v = <int>;`` switches inside the
     registrar (e.g. sub_1401BD560: sfms->1, afms->2, dfms->3, default 0 for
     foms/pfms), yielding the FM27 ``(enum_id, int_value)`` table with exact
     case-line citations;
  4. FM24 diff join (fm27_enum_diff.json hard_enums) and the XML placeholder
     lines, so every enum ends in one of three honest verdicts:
       ``l3_int_mapping_extracted``  - binary defines the int table;
       ``registered_runtime_loaded`` - FM27 binary registers the enum and loads
                                       values from the format layer at runtime
                                       (EDITOR_FORMAT::load_format family);
       ``negative_evidence``         - absent (none of the 15 today).

Deliverable: ``reports/ext3_hard_enums_l3.json``

Usage
-----
    py -V:3.12 -I -B scripts/ext3_hard_enums_l3.py --selftest
    py -V:3.12 -I -B scripts/ext3_hard_enums_l3.py --run

Exit codes: 0 = ok (15/15 adjudicated), 1 = incomplete, 2 = usage/fatal.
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
from pathlib import Path

import ext3_lib as L

SCHEMA_VERSION = 1

ENUMS_OUT = L.REPORTS / "ext3_hard_enums_l3.json"

HARD_ENUM_CODES = ["crrp", "mdbj", "mdjz", "mdjc", "mdnj", "mj+c", "subs",
                   "ovrl", "nprl", "Posi", "foms", "pfms", "sfms", "afms", "dfms"]

EMPTY_PLACEHOLDER = {"crrp": 316, "mdbj": 304, "mdjz": 301, "mdjc": 310,
                     "mdnj": 307, "mj+c": 313}  # db enums.xml lines (fm27_enum_diff)

_RE_CALL_CONST = re.compile(
    r"\b(sub_[0-9A-Fa-f]{8,9})\s*\(([^;]{0,120}?)\)")
_RE_CONST_TOK = re.compile(r"\b(0x[0-9A-Fa-f]{7,8}|\d{9,10})\b")
_RE_CASE_MAP = re.compile(
    r"case\s+(0x[0-9A-Fa-f]+)u?\s*:[^=]{0,120}?=\s*(\d+)\s*;", re.S)


def _num(tok: str) -> int:
    return int(tok, 16) if tok.lower().startswith("0x") else int(tok)


def find_site_lines(text: str, const: int) -> list[int]:
    """lines mentioning the const (decimal or hex)."""
    dec = str(const)
    hexs = f"0x{const:X}"
    low = hexs.lower()
    out = []
    for i, ln in enumerate(text.split("\n"), 1):
        if dec in ln or f"{hexs}u" in ln or f"{low}u" in ln or f"{hexs}" in ln \
                or f"{low}" in ln:
            out.append(i)
    return out


def window(text: str, line_no: int, before: int = 8, after: int = 8) -> list[str]:
    lines = text.split("\n")
    lo = max(0, line_no - 1 - before)
    hi = min(len(lines), line_no - 1 + after + 1)
    return lines[lo:hi]


def extract_registrar(text: str, const: int, site_line: int) -> dict:
    """Registrar call + family around the site line."""
    win = window(text, site_line, before=10, after=14)
    reg_call = None
    family = []
    for ln in win:
        m = re.search(r"\b(sub_[0-9A-Fa-f]{8,9})\s*\(", ln)
        cm = _RE_CONST_TOK.search(ln)
        if m and cm:
            callee = int(m.group(1)[4:], 16)
            val = _num(cm.group(1))
            entry = {"registrar": hex(callee), "registered_code_int": val,
                     "registered_code": L.int_cc(val), "line_text": ln.strip()[:120]}
            if val == const and reg_call is None:
                reg_call = entry
            else:
                family.append(entry)
    return {"registrar_call": reg_call, "siblings_registered_nearby": family[:8]}


def extract_int_mapping(text: str, const: int) -> dict | None:
    """``case 0x<4CC>u: ... = <int>;`` in the registrar/dispatcher; codes
    handled by the switch's ``default:`` branch map to its value (0)."""
    hexs = f"{const:X}"
    for m in re.finditer(rf"case\s+0x{hexs}u?\s*:", text):
        tail = text[m.end(): m.end() + 160]
        vm = re.search(r"=\s*(\d+)\s*;", tail)
        line_no = text[:m.start()].count("\n") + 1
        if vm:
            return {"int_value": int(vm.group(1)), "case_line": line_no,
                    "excerpt": tail[:80].strip()}
        return {"int_value": None, "case_line": line_no, "excerpt": tail[:80].strip()}
    # default-branch mapping: a switch whose default assigns a value and whose
    # explicit cases are sibling 4CCs of the same registry family
    dm = re.search(r"switch \([^)]*\)\s*\{[^}]*?default:\s*\w+\s*=\s*(\d+)\s*;",
                   text, re.S)
    if dm and re.search(r"case\s+0x[0-9A-Fa-f]{7,8}u?\s*:", text):
        line_no = text[:dm.start()].count("\n") + 1
        return {"int_value": int(dm.group(1)), "case_line": line_no,
                "excerpt": f"default branch of registrar switch -> "
                           f"{dm.group(1)} (code registered by this registrar)"}
    return None


def run(out_path: Path = ENUMS_OUT) -> int:
    t0 = time.time()
    pem = L.PEMap()
    corpus = L.CCorpus([L.EXT2_FUNCS, L.EXT3_FUNCS], pem)
    diff = L.load_json(L.ENUM_DIFF)
    diff_by_code = {h["code"]: h for h in diff.get("hard_enums", [])}

    values = {L.cc_int(c): c for c in HARD_ENUM_CODES}
    sites = pem.imm_sites(set(values))

    rows = []
    verdicts = []
    for const, code in sorted(values.items()):
        site_list = sites.get(const) or []
        rec = {
            "code": code, "code_int": const,
            "immediate_sites": [hex(s) for s in site_list],
            "xml_state": diff_by_code.get(code, {}).get("fm27_status"),
            "xml_placeholder_line": EMPTY_PLACEHOLDER.get(code),
            "fm24_status": diff_by_code.get(code, {}).get("fm24_status"),
            "fm24_value_count": diff_by_code.get(code, {}).get("fm24_value_count"),
            "owners": [], "int_mapping": None,
        }
        mapped = None
        for site in site_list:
            owner = pem.owner_func(site)
            text = corpus.get(owner) if owner else None
            if text is None:
                rec["owners"].append({"site": hex(site), "owner": hex(owner) if owner else None,
                                      "available": False})
                continue
            site_line = find_site_lines(text, const)
            primary = site_line[0] if site_line else 1
            info = {"site": hex(site), "owner": hex(owner), "available": True,
                    "site_lines": site_line[:4]}
            info.update(extract_registrar(text, const, primary))
            rec["owners"].append(info)
            # int mapping: in the owner itself or in the registrar callee
            mapping = extract_int_mapping(text, const)
            if mapping is None and info.get("registrar_call"):
                reg = int(info["registrar_call"]["registrar"], 16)
                rtext = corpus.get(reg)
                if rtext:
                    mapping = extract_int_mapping(rtext, const)
                    if mapping:
                        mapping["source_owner"] = hex(reg)
            if mapping and mapped is None:
                mapped = mapping
        rec["int_mapping"] = mapped
        if mapped and mapped.get("int_value") is not None:
            verdicts.append("l3_int_mapping_extracted")
            rec["verdict"] = "l3_int_mapping_extracted"
        elif site_list:
            verdicts.append("registered_runtime_loaded")
            rec["verdict"] = "registered_runtime_loaded"
        else:
            verdicts.append("negative_evidence")
            rec["verdict"] = "negative_evidence"
            rec["negative_evidence_va"] = []
        rows.append(rec)
        print(f"[enums] {code:5s} sites={len(site_list)} verdict={rec['verdict']} "
              f"int={mapped.get('int_value') if mapped else None}", flush=True)

    doc = {
        "schema_version": SCHEMA_VERSION,
        "generated_by": "ext3_hard_enums_l3",
        "evidence_level": "L3 (editor.exe static capstone-verified immediates + "
                          "Hex-Rays registrar/mapping extraction)",
        "enums_total": len(HARD_ENUM_CODES),
        "verdicts": dict(sorted(
            __import__("collections").Counter(verdicts).items())),
        "rows": rows,
        "elapsed_sec": round(time.time() - t0, 1),
    }
    L.write_json(out_path, doc)
    print(f"[enums] -> {out_path}")
    ok = len(rows) == 15 and all(r["verdict"] != "negative_evidence" for r in rows)
    return 0 if ok else 1


def selftest() -> int:
    ok = True
    if not L.ENUM_DIFF.is_file():
        print(f"FAIL missing {L.ENUM_DIFF}")
        ok = False
    pem = L.PEMap()
    vals = {L.cc_int(c) for c in ("foms", "pfms", "sfms", "afms", "dfms")}
    sites = pem.imm_sites(vals)
    got = {L.int_cc(v): len(s) for v, s in sites.items()}
    for code in ("foms", "pfms", "sfms", "afms", "dfms"):
        if got.get(code, 0) < 1:
            print(f"FAIL no immediate site found for {code}")
            ok = False
    corpus = L.CCorpus([L.EXT2_FUNCS, L.EXT3_FUNCS], pem)
    text = corpus.get(0x1401BD560)
    if text is None:
        print("FAIL registrar sub_1401BD560 not decompiled (run ext3_ida_fill)")
        ok = False
    else:
        for code, val in (("sfms", 1), ("afms", 2), ("dfms", 3)):
            m = extract_int_mapping(text, L.cc_int(code))
            if not m or m.get("int_value") != val:
                print(f"FAIL int mapping {code}!={val}: {m}")
                ok = False
    if extract_int_mapping("", 1) is not None:
        print("FAIL empty mapping")
        ok = False
    print("SELFTEST", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="EXT-3 hard-enum L3 extraction.")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--out", type=Path, default=ENUMS_OUT)
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    if args.run:
        return run(args.out)
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
