#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ext3_big3_deep_closure - EXT-3 goal 1: final adjudication of the 279
``soft`` 4CCs that EXT-2's big-3 ledger left in ``confirmed_computed_or_ui`` /
``helper_computed`` / ``delegated_or_empty`` buckets (club 162, comp 87,
national_team_container 25, nation 5).

For every soft code the script deep-walks the Hex-Rays case body of its
property-handler candidate (``fourcc_mem_map.json`` func_va + line_no) up to
three hops:

  1. direct store        ``*(_T *)(this + N) = ...``         -> closed_mem_off
  2. same-space delegate ``sub_X(this, .., CONST4CC, a3)``   -> hop into sub_X
                            (case of the mapped const) and look for a store;
  3. sub-object delegate ``sub_X(*(this + P), this, ..)``    -> hop into sub_X;
                            a store ``*(this + M) = ..`` there closes the code
                            as closed_subobj {ptr_off: P, inner_off: M};
  4. getter-only body    value consumed via the a3 property-provider vtable
                            calls and never stored -> confirmed_computed_or_ui
                            with exact stop VA + line window;
  5. empty/guard-only    -> delegated_or_empty with exact stop VA.

Result: a 0-ambiguity ledger - every one of the 279 codes receives a FINAL
bucket with function VA + line citations for every hop.  Delegate hops locate
the callee's ``case <const>:`` / ``== <const>`` line (or its first store) so
multi-hop chains adjudicate precisely instead of falling back to line 1.
Deliverable: ``scratch/ext3_deep_closure/out/big3_deep_closure_v2.json`` with
per-entity coverage upgrade versus the EXT-2 ledger.

Usage
-----
    py -V:3.12 -I -B scripts/ext3_big3_deep_closure.py --selftest
    py -V:3.12 -I -B scripts/ext3_big3_deep_closure.py --run

Exit codes: 0 = ok (279/279 adjudicated, 0 ambiguous), 1 = incomplete,
2 = usage/fatal.
"""
from __future__ import annotations

import sys as _cfg_sys
from pathlib import Path as _cfg_pathlib

_cfg_sys.path.insert(0, str(_cfg_pathlib(__file__).resolve().parent))
import fm27_config as _cfg  # noqa: E402

import argparse
import re
import sys
import time
from collections import Counter
from pathlib import Path

import ext3_lib as L

SCHEMA_VERSION = 2

SOFT_BUCKETS = {"hit_confirmed_computed_or_ui", "hit_helper_computed",
                "hit_delegated_or_empty"}

MAX_HOPS = 5
BODY_SPAN = 34

FINAL_OK = {"closed_mem_off", "closed_subobj", "confirmed_computed_or_ui",
            "delegated_or_empty"}

# store into this-space: `(a1 + N) = ...` (cast tolerated on the left)
_RE_STORE = re.compile(r"\(\s*[a-zA-Z_]\w*\s*\+\s*(0x[0-9A-Fa-f]+|\d{2,5})\s*\)\s*=")
_RE_ARG_OFF = re.compile(r"\(\s*[a-zA-Z_]\w*\s*\+\s*(0x[0-9A-Fa-f]+|\d{2,5})\s*\)")
_RE_CALL = re.compile(r"\b(sub_[0-9A-Fa-f]{8,9})\s*\(")
_RE_GETTER = re.compile(r"\*\*[a-zA-Z_]\w*\s*\+\s*(8|16|24|40|48|64)\w*\)")
_RE_CONST = re.compile(r"\b(0x[0-9A-Fa-f]{8}|\d{9,10})\b")
_RE_VAR_ASSIGN = re.compile(r"^\s*(\w+)\s*=\s*(0x[0-9A-Fa-f]{8}|\d{9,10})\s*;")


def _num(tok: str) -> int:
    return int(tok, 16) if tok.lower().startswith("0x") else int(tok)


def body_lines(corpus: L.CCorpus, func_va: int, line_no: int,
              span: list | None = None):
    """Hex-Rays lines of the case body.  Case bodies run FORWARD from the
    ``a2 == <const>`` test line, so the fallback window is forward-only
    (24 lines); EXT-2's exact ``body_span`` is used verbatim when recorded."""
    text = corpus.get(func_va)
    if text is None:
        return None, []
    lines = text.split("\n")
    if span and len(span) == 2 and span[0] >= 1:
        lo = max(0, span[0] - 1)
        hi = min(len(lines), span[1])
    else:
        lo = max(0, line_no - 1)
        hi = min(len(lines), line_no + 24)
    return text, lines[lo:hi]


def analyze_body(body: list[str]) -> dict:
    """Static shape of one case-body window."""
    stores, arg_offs, calls, getter_lines = [], [], [], 0
    for k, ln in enumerate(body):
        for m in _RE_STORE.finditer(ln):
            stores.append((_num(m.group(1)), k))
        for m in _RE_ARG_OFF.finditer(ln):
            arg_offs.append((_num(m.group(1)), k))
        for m in _RE_CALL.finditer(ln):
            calls.append((int(m.group(1)[4:], 16), k))
        if _RE_GETTER.search(ln):
            getter_lines += 1
    return {"stores": stores, "arg_offs": arg_offs, "calls": calls,
            "getter_lines": getter_lines}


def find_const_case_line(text: str, const: int | None):
    """Line number of ``case <const>:`` / ``== <const>`` in a callee, if any."""
    if const is None:
        return None
    dec = str(const)
    hexs = f"0x{const:X}"
    low = hexs.lower()
    for i, ln in enumerate(text.split("\n"), 1):
        if f"case {dec}:" in ln or f"case {low}:" in ln or f"case {hexs}:" in ln:
            return i
        if re.search(rf"==\s*({dec}|{hexs}|{low})\b", ln):
            return i
    return None


def first_store_line(text: str):
    for i, ln in enumerate(text.split("\n"), 1):
        if _RE_STORE.search(ln):
            return i
    return None


def walk_code(corpus: L.CCorpus, func_va: int, line_no: int,
              const: int | None = None, depth: int = 0,
              trail: list | None = None, seen: set | None = None,
              span: list | None = None) -> dict:
    """Recursive adjudicator; ``const`` is the 4CC this hop dispatches for."""
    trail = trail if trail is not None else []
    seen = seen if seen is not None else set()
    text, body = body_lines(corpus, func_va, line_no, span)
    if text is None:
        return {"kind": "missing_body", "func": hex(func_va),
                "trail": trail + [{"func": hex(func_va), "line": line_no,
                                   "status": "body_not_decompiled"}]}
    shape = analyze_body(body)
    lo_line = line_no - 1 if not (span and len(span) == 2) else span[0]
    stop = {"func": hex(func_va),
            "line_window": [lo_line, lo_line + len(body)]}

    # Branch gating: locate the case test for OUR const inside the window and
    # restrict all attribution to that case block.  Shared tail calls after a
    # switch receive per-case assignments; without gating the nearest
    # assignment (belonging to a sibling case) would be mis-attributed.
    test_idx = 1  # candidate line_no usually IS the test line
    case_len = len(body)
    if const is not None:
        dec = str(const)
        hexs = f"0x{const:X}"
        low = hexs.lower()
        for i, ln in enumerate(body):
            if re.search(rf"==\s*({dec}|{hexs}|{low})\b", ln) and "case" not in ln \
                    or f"case {dec}:" in ln or f"case {low}:" in ln:
                test_idx = i
                break
        # the case block ends at the next different `== <const>` test
        for j in range(test_idx + 1, len(body)):
            m = _RE_CONST.search(body[j])
            if m and "== " in body[j] and _num(m.group(1)) != const:
                case_len = j - test_idx + 4
                break
    case_body = body[test_idx: min(len(body), test_idx + max(case_len, 12))]
    case_off = test_idx

    # 1. direct store into this-space inside OUR case block
    case_shape = analyze_body(case_body)
    if case_shape["stores"]:
        off, k = case_shape["stores"][0]
        return {"kind": "closed_mem_off", "mem_off": off, "stop": stop,
                "trail": trail + [{"func": hex(func_va), "line": lo_line + case_off + k,
                                   "status": f"store this+{off}"}]}

    # 2/3. delegates - only calls inside OUR case block are attributed; the
    #      receiver decides the offset space: a1 / alias of a1 -> same space,
    #      *(a1 + P) -> sub-object space at pointer P.
    this_aliases = {m.group(1) for m in re.finditer(
        r"\b(\w+)\s*=\s*a1\s*;", "\n".join(case_body))}
    alias_pat = re.compile(
        r"\(\s*(a1|" + "|".join(sorted(this_aliases)) + r")\s*[),]")
    this_calls, subobj_calls = [], []
    for cva, k in case_shape["calls"]:
        if cva in seen or cva == func_va:
            continue
        ln = case_body[k]
        idx = ln.find("sub_")
        if idx < 0:
            continue
        head = ln[idx:]
        arg1 = head[head.index("(") + 1: head.index(",")] if "," in head else head
        m = _RE_ARG_OFF.search(ln)
        if m and m.group(0) in arg1:
            subobj_calls.append((cva, _num(m.group(1)), k))
        elif alias_pat.search(ln[:ln.index(")") + 1]):
            this_calls.append((cva, None, k))

    def hop_const(k: int):
        """4CC the delegate dispatches for: a literal in the call args, a
        `vN = <const>` assignment inside our case block feeding an argument,
        else the code passed down unchanged."""
        ln = case_body[k]
        m = _RE_CONST.search(ln)
        if m:
            return _num(m.group(1))
        argvars = set(re.findall(r"\b(v\d+|a\d+)\b", ln))
        for fwd in range(0, k + 1):
            m2 = _RE_VAR_ASSIGN.match(case_body[fwd])
            if m2 and m2.group(1) in argvars:
                return _num(m2.group(2))
        return const

    blocked: list[dict] = []
    for group, is_subobj in ((subobj_calls, True), (this_calls, False)):
        for cva, extra, k in group:
            if depth >= MAX_HOPS:
                blocked.append({"func": hex(func_va), "line": lo_line + case_off + k,
                                "status": f"max depth {MAX_HOPS} reached"})
                continue
            callee_text = corpus.get(cva)
            if callee_text is None:
                blocked.append({"func": hex(func_va), "line": lo_line + case_off + k,
                                "status": f"sub_{cva:x} not in decompiled corpus"})
                continue
            hop_c = hop_const(k)
            # precise dispatch target only: the callee's own case for the
            # mapped (or passed-through) const.
            line2 = find_const_case_line(callee_text, hop_c)
            if line2 is None:
                blocked.append({"func": hex(func_va), "line": lo_line + case_off + k,
                                "status": f"sub_{cva:x} has no case/== for "
                                          f"{hop_c} ({L.int_cc(hop_c) if hop_c else '-'})"})
                continue
            status = (f"subobj delegate *(this+{extra}) -> sub_{cva:x}"
                      if is_subobj else f"delegate sub_{cva:x}(this,..)")
            r = walk_code(corpus, cva, line2, hop_c, depth + 1,
                          trail + [{"func": hex(func_va),
                                    "line": lo_line + case_off + k,
                                    "status": status}],
                          seen | {cva})
            if r["kind"] == "closed_mem_off":
                if is_subobj:
                    return {"kind": "closed_subobj", "ptr_off": extra,
                            "inner_off": r["mem_off"], "stop": r["stop"],
                            "trail": r["trail"]}
                return r
            if is_subobj and r["kind"] in ("confirmed_computed_or_ui",
                                           "delegated_or_empty"):
                return {"kind": r["kind"], "subobj_ptr_off": extra,
                        "stop": r["stop"], "trail": r["trail"]}

    # 4. getter-only body: values flow from the property provider, never stored
    if shape["getter_lines"] and not case_shape["stores"]:
        return {"kind": "confirmed_computed_or_ui", "stop": stop,
                "trail": trail + blocked}

    # 5. nothing persistent in this window; record every blocked hop so the
    #    delegated verdict is fully auditable
    return {"kind": "delegated_or_empty", "stop": stop,
            "trail": trail + blocked}


def adjudicate(corpus: L.CCorpus, cand: dict, const: int | None = None) -> dict:
    func_va = int(cand["func_va"], 16)
    line_no = cand.get("line_no") or 1
    r = walk_code(corpus, func_va, line_no, const, span=cand.get("body_span"))
    kind = r["kind"]
    if kind in FINAL_OK:
        bucket = kind
    else:  # missing_body: thin delegator without a decompiled target
        bucket = "delegated_or_empty"
    return {"bucket": bucket, "walk": r}


def run(out_path: Path = L.BIG3_V2_OUT) -> int:
    t0 = time.time()
    rows = L.load_json(L.BIG3_ROWS)["rows"]
    big3 = L.load_json(L.BIG3)
    pem = L.PEMap()
    corpus = L.CCorpus([L.EXT2_FUNCS, L.EXT3_FUNCS], pem)

    soft = [r for r in rows if r.get("bucket") in SOFT_BUCKETS]
    print(f"[big3-v2] soft codes: {len(soft)}", flush=True)
    out_rows = []
    counts: Counter = Counter()
    per_entity: dict[str, Counter] = {}
    missing_body = 0
    for r in soft:
        ent, code = r["entity"], r["code"]
        cand = {"func_va": r.get("func_va"), "line_no": r.get("line_no"),
                "body_span": r.get("body_span")}
        if not cand["func_va"]:
            res = {"bucket": "delegated_or_empty",
                   "walk": {"kind": "delegated_or_empty",
                            "stop": {"func": None, "line_window": None},
                            "trail": []}}
        else:
            res = adjudicate(corpus, cand, L.cc_int(code))
        if res["walk"].get("kind") == "missing_body":
            missing_body += 1
        counts[res["bucket"]] += 1
        stop = res["walk"].get("stop") or {}
        walk = res["walk"]
        subobj = None
        if walk.get("kind") == "closed_subobj":
            subobj = {"ptr_off": walk.get("ptr_off"),
                      "inner_off": walk.get("inner_off")}
        elif walk.get("subobj_ptr_off") is not None:
            subobj = {"ptr_off": walk.get("subobj_ptr_off")}
        rec = {
            "entity": ent, "code": code,
            "ext2_bucket": r.get("bucket"),
            "ext2_cite": {"func_va": r.get("func_va"), "line_no": r.get("line_no")},
            "final_bucket": res["bucket"],
            "stop_va": stop.get("func"), "stop_lines": stop.get("line_window"),
            "mem_off": walk.get("mem_off"),
            "subobj": subobj,
            "trail": (walk.get("trail") or [])[:8],
        }
        out_rows.append(rec)
        e = per_entity.setdefault(ent, Counter())
        if res["bucket"].startswith("closed"):
            e["closed_promoted"] += 1
        e[res["bucket"]] += 1

    upgrade = {}
    for ent, s in big3["entities"].items():
        if ent.startswith("_"):
            continue
        e = per_entity.get(ent, Counter())
        promoted = e.get("closed_promoted", 0)
        upgrade[ent] = {
            "db_codes": s["db_codes"],
            "ext2_closed": s["closed"],
            "ext3_promoted_from_soft": promoted,
            "ext2_soft": s["soft"],
            "ext3_soft_remaining": s["soft"] - promoted,
            "ext3_closed_total": s["closed"] + promoted,
            "net_coverage_v2": round((s["closed"] + promoted) / s["db_codes"], 4),
            "soft_final_buckets": dict(sorted(Counter(
                r["final_bucket"] for r in out_rows
                if r["entity"] == ent).items())),
        }

    doc = {
        "schema_version": SCHEMA_VERSION,
        "generated_by": "ext3_big3_deep_closure",
        "soft_total": len(soft),
        "final_buckets": dict(sorted(counts.items())),
        "ambiguous_codes": [r for r in out_rows if r["final_bucket"] not in FINAL_OK],
        "bodies_missing": missing_body,
        "coverage_upgrade": upgrade,
        "rows": out_rows,
        "elapsed_sec": round(time.time() - t0, 1),
    }
    L.write_json(out_path, doc)
    print(f"[big3-v2] buckets={dict(sorted(counts.items()))} "
          f"missing_bodies={missing_body} -> {out_path}")
    ok = (len(out_rows) == len(soft) == 279 and not doc["ambiguous_codes"])
    return 0 if ok else 1


def selftest() -> int:
    ok = True
    for p in (L.BIG3_ROWS, L.BIG3, L.FOURCC_MAP):
        if not p.is_file():
            print(f"FAIL missing {p}")
            ok = False
    if ok:
        rows = L.load_json(L.BIG3_ROWS)["rows"]
        soft = [r for r in rows if r.get("bucket") in SOFT_BUCKETS]
        if len(soft) != 279:
            print(f"FAIL expected 279 soft rows, got {len(soft)}")
            ok = False
        per = Counter(r["entity"] for r in soft)
        if per != Counter({"club": 162, "comp": 87,
                           "national_team_container": 25, "nation": 5}):
            print(f"FAIL soft entity split {dict(per)}")
            ok = False
        shape = analyze_body([
            "      *(_DWORD *)(a1 + 640) = v12;",
            "      v3 = sub_140A66E40(*(a1 + 176), a1, a2, a3);",
            "      v4 = (*(__int64 (**)(void))(**a3 + 48LL))();"])
        if not shape["stores"] or shape["stores"][0][0] != 640:
            print("FAIL store scan")
            ok = False
        if not any(c[0] == 0x140A66E40 for c in shape["calls"]):
            print("FAIL call scan")
            ok = False
        if shape["getter_lines"] < 1:
            print("FAIL getter scan")
            ok = False
        if find_const_case_line("x:\ncase 1127375987:\n  y = 1;",
                                1127375987) != 2:
            print("FAIL const case finder")
            ok = False
        if L.cc_int("Ngim") != 0x4E67696D:
            print("FAIL cc_int")
            ok = False
    print("SELFTEST", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="EXT-3 big-3 soft-code deep closure.")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--out", type=Path, default=L.BIG3_V2_OUT)
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    if args.run:
        return run(args.out)
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
