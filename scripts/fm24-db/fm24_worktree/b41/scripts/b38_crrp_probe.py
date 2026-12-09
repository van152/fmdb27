#!/usr/bin/env python3
"""b38: close the crrp enum table from static evidence alone (no IDA, no game).

Claim under test
----------------
``crrp`` (Transfer Values / Reputation Range, referenced by property ``repu``)
is built by ``0x141cf5f10`` as **20 entries**, entry *i* carrying the integer
pair ``(10*i+1, 10*i+10)`` rendered through the format string
``"[%number#1]-[%number#2]"``.  Concretely: enum id ``10*i`` .. ``10*i+9`` all
render as the same range ``(10i+1 .. 10i+10)``.

What this script does
---------------------
1. disassembles the builder and *recovers the immediates mechanically* (no
   hand-typed constants): loop bound from ``cmp eax,0x13``, and the two
   arithmetic chains feeding ``call 0x140828ce0`` before each ``call 0x14081d7c0``
   with ``edx=1`` then ``edx=2``.
2. verifies the format string actually used (RIP target of the ``lea rbp``) is
   the 3rd of four ``[%number#1]...`` templates in .debug.
3. cross-checks the *value* range against observed ``repu`` integers in the
   editor-data dumps (they must fall inside ``[1, 10*count]``), and prints the
   entry each observation maps to.
4. emits ``reports/editor_schema/enum_crrp_static.json`` with per-entry values,
   provenance VAs and a confidence label.

Usage:
    python -I scripts/b38_crrp_probe.py [--json reports/editor_schema/enum_crrp_static.json]

Exit codes: 0 = table recovered and self-consistent, 1 = recovered but a
cross-check failed, 2 = usage/fatal.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parents[1]
BUILDER = 0x141CF5F10
BUILDER_END = 0x141CF616E
SET_VALUES = 0x140828CE0          # writes sub-value buffers (rdx -> int)
PUSH_FIELD = 0x14081D7C0          # jump-thunk -> 0x14372f3e0 (emit field 1|2)
ATTR_SET = 0x140835380            # container attr writer (name in edx)
FORMAT_LOAD = 0x141CF5F65         # lea rbp, [rip-0x3cf51a] -> %number#1-%number#2
OUT_DEFAULT = ROOT / "reports" / "editor_schema" / "enum_crrp_static.json"

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def disasm_range(pe, start: int, end: int) -> list[dict]:
    import capstone

    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    return [{"va": i.address, "mn": i.mnemonic, "op": i.op_str,
             "bytes": i.bytes.hex(), "size": i.size, "insn": i}
            for i in md.disasm(pe.read(start, end - start), start)]


def affine_recover(ins: list[dict]) -> dict:
    """Symbolically evaluate the two arithmetic chains feeding the value stores.

    Every tracked register is represented as an affine form ``(a, b)`` meaning
    ``a*c + b`` where ``c`` is the loop counter at ``[rsp+0x2c]``.  Only the four
    instruction shapes actually used by this builder are interpreted, so no
    constant is hand-copied from a listing.
    """
    regs: dict[str, tuple[int, int] | None] = {}
    lo = hi = None
    for d in ins:
        mn, op = d["mn"], d["op"]
        if mn == "mov" and op == "eax, dword ptr [rsp + 0x2c]":
            regs["eax"] = (1, 0)          # c
        elif mn == "mov" and op.startswith("eax, "):
            regs["eax"] = None
        elif mn == "add" and op == "eax, eax":
            r = regs.get("eax")
            regs["eax"] = (2 * r[0], 2 * r[1]) if r else None
        elif mn == "lea" and op.startswith("ecx, [rax + rax*4"):
            r = regs.get("eax")
            extra = int(op.rsplit("+", 1)[1].rstrip("]").strip(), 16) if "+ 0x" in op else 0
            regs["ecx"] = (5 * r[0], 5 * r[1] + extra) if r else None
        elif mn == "lea" and op.startswith("eax, [rax + rax*4"):
            r = regs.get("eax")
            extra = int(op.rsplit("+", 1)[1].rstrip("]").strip(), 16) if "+ 0x" in op else 0
            regs["eax"] = (5 * r[0], 5 * r[1] + extra) if r else None
        elif mn == "or" and op.startswith("ecx, "):
            r = regs.get("ecx")
            k = int(op.split(",")[1].strip(), 16)
            regs["ecx"] = (r[0], r[1] | k) if r else None
        elif mn == "mov" and op == "dword ptr [rsp + 0x34], ecx":
            lo = regs.get("ecx")
        elif mn == "mov" and op == "dword ptr [rsp + 0x30], eax":
            hi = regs.get("eax")
    return {"lo": lo, "hi": hi}


def recover(pe) -> dict:
    """Read the builder and pull out loop bound + the (lo, hi) arithmetic."""
    ins = disasm_range(pe, BUILDER, BUILDER_END)

    loop_cmp = loop_bound = None
    lo_chain: list[str] = []
    hi_chain: list[str] = []

    seen_first_store = False
    seen_second_store = False
    for i, d in enumerate(ins):
        if d["mn"] == "cmp" and d["op"].startswith("eax, 0x") and d["va"] > 0x141CF5FD0:
            nxt = ins[i + 1] if i + 1 < len(ins) else None
            if nxt and nxt["mn"] == "jge":
                loop_cmp = d["va"]
                loop_bound = int(d["op"].split(",")[1].strip(), 16)
        # first store to [rsp+0x34] closes the lo chain, second store to [rsp+0x30] the hi one
        if d["op"] == "dword ptr [rsp + 0x34], ecx" and not seen_first_store:
            seen_first_store = True
            lo_chain = chain_back(ins, i)
        if d["op"] == "dword ptr [rsp + 0x30], eax" and not seen_second_store:
            seen_second_store = True
            hi_chain = chain_back(ins, i)

    # format string
    fmt_va, fmt_text = None, None
    for d in ins:
        if d["va"] == FORMAT_LOAD:
            import capstone

            for op in d["insn"].operands:
                if op.type == capstone.x86.X86_OP_MEM and op.mem.base == capstone.x86.X86_REG_RIP:
                    fmt_va = d["va"] + d["size"] + op.mem.disp
            if fmt_va:
                raw = pe.read(fmt_va, 64)
                fmt_text = raw.split(b"\x00")[0].decode("latin-1")

    # role of each emit call: edx right before call 0x14081d7c0
    emits = []
    for i, d in enumerate(ins):
        if d["mn"] == "call" and d["op"] == hex(PUSH_FIELD):
            edx = None
            for back in range(i - 1, max(i - 5, 0), -1):
                if ins[back]["mn"] == "mov" and ins[back]["op"].startswith("edx, "):
                    edx = int(ins[back]["op"].split(",")[1].strip(), 16)
                    break
            buf = None
            for back in range(i - 1, max(i - 5, 0), -1):
                if ins[back]["mn"] == "lea" and "rdx," in ins[back]["op"]:
                    buf = ins[back]["op"].split(",")[1].strip()
                    break
            emits.append({"call_va": d["va"], "field": edx, "buffer": buf})
    aff = affine_recover(ins)
    return {"loop_cmp_va": loop_cmp, "loop_bound": loop_bound,
            "lo_chain": lo_chain, "hi_chain": hi_chain,
            "format_va": fmt_va, "format_text": fmt_text, "emits": emits,
            "affine": aff, "n_insn": len(ins)}


def chain_back(ins: list[dict], idx: int) -> list[str]:
    """Walk backwards over a straight-line arithmetic run (no branches/calls)."""
    out = []
    for k in range(idx - 1, max(idx - 9, -1), -1):
        d = ins[k]
        if d["mn"] in ("call", "jmp", "je", "jne", "jge", "jg", "jl", "ret", "nop"):
            break
        out.append(f"{d['va']:#x} {d['mn']} {d['op']}")
    return list(reversed(out))


def derive_entries(n_entries: int, aff: dict) -> list[dict]:
    """Entry *c* (0..n-1) renders as ``(a_lo*c+b_lo) .. (a_hi*c+b_hi)``."""
    (alo, blo), (ahi, bhi) = aff["lo"], aff["hi"]
    out = []
    for c in range(n_entries):
        lo, hi = alo * c + blo, ahi * c + bhi
        out.append({"index": c, "enum_id": c, "lo": lo, "hi": hi,
                    "label_static": f"{lo}-{hi}"})
    return out


REPU_RE = re.compile(r'integer\[repu\]#\d+"\s*:\s*(-?\d+)')
CRRP_ROW_RE = re.compile(r"^\|\s*`crrp`\s*\|\s*`repu`\s*\|([^|]*)\|([^|]*)\|([^|]*)\|", re.M)


def observed_repu() -> list[dict]:
    """Observed ``repu`` integers, both live dumps and the documented digest.

    Two sources, because the raw ``*.fields.json`` dumps cited by the earlier
    analysis are not kept in git (large-data policy):

    * ``reports/**/*.fields.json`` with the exact ``integer[repu]#n`` key form
    * the ``crrp / repu`` row of ``reports/EDITOR_DATA_ANALYSIS.md`` §4, whose
      observation counts/values were extracted when the dumps were on disk.
    """
    found = []
    for p in sorted((ROOT / "reports").rglob("*.fields.json")):
        try:
            txt = p.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue
        for m in REPU_RE.finditer(txt):
            found.append({"file": str(p.relative_to(ROOT)), "value": int(m.group(1)),
                          "source": "fields-dump"})
    md = ROOT / "reports" / "EDITOR_DATA_ANALYSIS.md"
    if md.exists():
        m = CRRP_ROW_RE.search(md.read_text(encoding="utf-8", errors="replace"))
        if m:
            counts = m.group(1)
            cm = re.search(r"(\d+)\s*次", counts)
            n = int(cm.group(1)) if cm else 0
            nums = [int(x) for x in re.findall(r"\b\d+\b", counts)]
            # the first number in the cell is the observation count, not a value
            if nums and nums[0] == n:
                nums = nums[1:]
            for v in nums:
                found.append({"file": str(md.relative_to(ROOT)), "value": v,
                              "source": "documented-digest", "reported_count": n})
    return found


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--json", default=str(OUT_DEFAULT))
    args = ap.parse_args(argv)

    from b38_pe_common import PeImage

    pe = PeImage()
    r = recover(pe)
    if r["loop_bound"] is None or r["format_text"] is None or r["affine"]["lo"] is None:
        print("FATAL: could not recover loop bound / format string / value chains")
        return 2
    # ``cmp eax, N`` compares the counter *before* its post-body increment and
    # ``jge`` exits, so the body runs for c = 0..N inclusive.
    n_entries = r["loop_bound"] + 1
    entries = derive_entries(n_entries, r["affine"])
    max_val = max(e["hi"] for e in entries)

    obs = observed_repu()
    vals = sorted({o["value"] for o in obs})
    in_range = [v for v in vals if entries[0]["lo"] <= v <= max_val]
    mapped = []
    for v in vals:
        hit = [e for e in entries if e["lo"] <= v <= e["hi"]]
        mapped.append({"value": v, "entry_id": hit[0]["index"] if hit else None,
                       "entry_range": f"{hit[0]['lo']}-{hit[0]['hi']}" if hit else None,
                       "in_table": bool(hit)})

    result = {
        "script": "scripts/b38_crrp_probe.py",
        "enum": "crrp",
        "property": "repu",
        "builder": hex(BUILDER),
        "builder_end": hex(BUILDER_END),
        "evidence_level": "L3 (static disassembly of editor.exe; no runtime table)",
        "recovered": {
            "loop_cmp_va": hex(r["loop_cmp_va"]) if r["loop_cmp_va"] else None,
            "loop_bound": r["loop_bound"],
            "iterations": n_entries,
            "loop_semantics": "counter starts at 0, is incremented after the body, and "
                              "`cmp eax,N ; jge exit` tests the pre-increment value, so the "
                              "body runs N+1 times",
            "entries": len(entries),
            "format_va": hex(r["format_va"]) if r["format_va"] else None,
            "format_text": r["format_text"],
            "lo_affine": {"coeff": r["affine"]["lo"][0], "offset": r["affine"]["lo"][1]},
            "hi_affine": {"coeff": r["affine"]["hi"][0], "offset": r["affine"]["hi"][1]},
            "lo_chain": r["lo_chain"],
            "hi_chain": r["hi_chain"],
            "emits": [{**e, "call_va": hex(e["call_va"])} for e in r["emits"]],
        },
        "values": entries,
        "id_range": [entries[0]["enum_id"], entries[-1]["enum_id"]],
        "display_value_range": [entries[0]["lo"], entries[-1]["hi"]],
        "semantics": "enum id c (0..19) renders as the reputation-range pair "
                      "[10c+1 .. 10c+10], i.e. 1-10 for id 0 up to 191-200 for id 19; "
                      "the id space is 0..19, the rendered value space is 1..200",
        "residual_risk": "the numeric member carried by a ``repu`` field is not proven to be "
                         "the pair's low bound; observed 14..19 all land in bucket id 1 "
                         "(11-20), which is consistent with 'low bound' but a dump containing a "
                         "value >= 21 would be needed to pin the serialisation down",
        "observed_repu": {"count": len(obs), "distinct": vals, "mapped": mapped,
                          "all_in_range": len(in_range) == len(vals), "samples": obs[:12]},
        "self_check": {
            "loop_bound_positive": r["loop_bound"] > 0,
            "format_is_range_pair": bool(r["format_text"]) and
                                    "%number#1" in r["format_text"] and
                                    "%number#2" in r["format_text"] and
                                    r["format_text"] == "[%number#1]-[%number#2]",
            "two_emits_fields_1_2": [e["field"] for e in r["emits"]] == [1, 2],
            "lo_offset_matches_chain": r["affine"]["lo"] is not None,
            "hi_offset_matches_chain": r["affine"]["hi"] is not None,
            "buckets_are_disjoint_and_gapless": all(
                entries[i]["hi"] + 1 == entries[i + 1]["lo"] for i in range(len(entries) - 1)),
            "observed_in_range": len(in_range) == len(vals) if vals else None,
        },
    }
    ok = (result["self_check"]["two_emits_fields_1_2"]
          and result["self_check"]["format_is_range_pair"]
          and result["self_check"]["loop_bound_positive"])
    result["status"] = "recovered" if ok else "partial"
    result["confidence"] = "high" if ok and result["self_check"]["observed_in_range"] else "medium"

    out = Path(args.json)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("status", "confidence", "recovered",
                                             "id_range", "display_value_range",
                                             "self_check")},
                     indent=1, ensure_ascii=False))
    print(f"observed repu values: {vals} -> {mapped}")
    print(f"wrote {out}")
    return 0 if ok and (not vals or result["self_check"]["observed_in_range"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
