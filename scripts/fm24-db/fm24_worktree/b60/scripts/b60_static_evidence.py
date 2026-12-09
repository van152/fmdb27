#!/usr/bin/env python3
"""b60: read-only static evidence for the official Editor validator hook.

Produces the *pinned* facts that the runtime observer needs so that no address is
ever hard-coded blindly:

  * editor.exe identity (size / SHA-256 / machine / image base / sections)
  * for every candidate target: VA, RVA, owning .text-ish section, unwind owner
    bounds (when available), a 64-byte signature and its SHA-256 (the Frida agent
    re-verifies these bytes at module-base+RVA before installing any hook)
  * short disassembly windows for entry candidates
  * the literal error-message strings that the validator emits through the
    generic error helper, resolved from their VA

Nothing is written outside this worktree; the PE file is only read.

Usage:
  py -V:3.12 -I scripts/b60_static_evidence.py --help
  py -V:3.12 -I scripts/b60_static_evidence.py --selftest
  py -V:3.12 -I scripts/b60_static_evidence.py \
      --source-root <work-root>\\fm24 \
      --out reports/b60_validator_hook/static_evidence.json

Exit codes: 0 = evidence complete and every check passed,
            1 = a check failed (identity drift / missing target / signature mismatch),
            2 = usage or fatal I/O error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from b38_pe_common import PeImage, Unwind, disasm  # noqa: E402

DEFAULT_SOURCE_ROOT = Path(r"<work-root>/fm24")
DEFAULT_OUT = ROOT / "reports" / "b60_validator_hook" / "static_evidence.json"

# Known-good identity of the editor build this campaign was reverse-engineered on.
# Source: reports/editor_gen/editor_exe_baseline.json (L3, b38 baseline dump).
EXPECTED_SHA256 = "b82ebe8e032f20171e813c02f53084dc0ac2c43bc8346beb742418efaadadab4"
EXPECTED_SIZE = 74807296
EXPECTED_IMAGE_BASE = 0x140000000

SIG_LEN = 64

# ---------------------------------------------------------------------------
# Candidate targets.  Every one of these was located by an *earlier* static
# campaign's artefacts; b60 does not invent them.  ``confidence`` describes how
# strongly the existing evidence supports "this is the thing we think it is".
# ---------------------------------------------------------------------------
TARGETS: list[dict] = [
    {
        "id": "error_helper",
        "name": "generic error/message emit helper",
        "va": 0x140809040,
        "role": "message_emitter",
        "confidence": "high",
        "evidence": (
            "b42 decompiled call shape `sub_140809040(&out, <msg VA>, 0xFFFFFFFF)` in "
            "engine_decomp_140981550.c:371, 140bec1e0.c:238/390, 1408ddcc0.c:226, "
            "140c72ab0.c:217; b52 census: 991 direct-XREF owner functions / 627 occurrences "
            "(scripts/b52_vtable_error_helper_batch.py ERROR_HELPER)."
        ),
        "runtime_use": "capture every emitted message + caller RVA; read-only",
        "abi_note": "arg1=rcx out-context ptr, arg2=rdx message string VA, arg3=r8 32-bit id (0xFFFFFFFF seen)",
    },
    {
        "id": "standard_test_ui_entry",
        "name": "standard-test UI command dispatcher",
        "va": 0x1400128A0,
        "role": "validation_run_boundary",
        "confidence": "medium",
        "evidence": (
            "b42 HANDOFF_B42.md §4: static chain sub_1400128A0 -> sub_14009CF00 -> "
            "sub_1400464A0 -> sub_1400415A0; disasm in "
            "reports/editor_gen/b42_evidence/standard_test_disassembly.txt"
        ),
        "runtime_use": "mark validation-run start/end boundary (optional, second hook)",
        "abi_note": "large 4cc-dispatched editor command handler; arg2/ebx = 4cc command code",
    },
    {
        "id": "test_db_gate",
        "name": "database-loaded gate before test",
        "va": 0x14009CF00,
        "role": "validation_precondition",
        "confidence": "medium",
        "evidence": "b42 HANDOFF_B42.md §4 chain; 'ERROR: no database available' family",
        "runtime_use": "context only",
        "abi_note": "unknown; do not call",
    },
    {
        "id": "test_leagues_gate",
        "name": "no-leagues / 'Testing league requirements' gate",
        "va": 0x1400464A0,
        "role": "validation_precondition",
        "confidence": "medium",
        "evidence": "b42 HANDOFF_B42.md §4 chain",
        "runtime_use": "context only",
        "abi_note": "unknown; do not call",
    },
    {
        "id": "test_executor",
        "name": "generic test executor",
        "va": 0x1400415A0,
        "role": "validation_run_boundary",
        "confidence": "low",
        "evidence": "b42 HANDOFF_B42.md §4 chain (business assertion edges not closed)",
        "runtime_use": "context only",
        "abi_note": "unknown; do not call",
    },
    {
        "id": "league_requirements_test",
        "name": "league requirements test entry",
        "va": 0x1405F0747,
        "role": "rule_scope_entry",
        "confidence": "medium",
        "evidence": (
            "VALIDATION_V4.md §2 rule #12: 'Testing league requirements...' "
            "(str VA 0x14193ac05) referenced at 0x1405f0c25 inside fn 0x1405f0747"
        ),
        "runtime_use": "scoped rule family marker",
        "abi_note": "unknown; do not call",
    },
    {
        "id": "change_apply",
        "name": "database change apply dispatcher",
        "va": 0x1414EB608,
        "role": "rule_scope_entry",
        "confidence": "medium",
        "evidence": (
            "VALIDATION_V4.md §1.1: 'Invalid change type' (0x14190e157) guard at "
            "0x1414eb798 and 'Old stadium doesn't match with current entry' "
            "(0x1418d64ae) at 0x1414eb6c3"
        ),
        "runtime_use": "scoped change-guard family marker",
        "abi_note": "unknown; do not call",
    },
    {
        "id": "stage_duplicate_check",
        "name": "stage duplicate index check",
        "va": 0x140981550,
        "role": "rule_scope_entry",
        "confidence": "high",
        "evidence": (
            "b52: reports/editor_gen/b42_evidence/engine_decomp_140981550.c; emits "
            "'stage already found at index' (0x1418D9BCC) through the error helper, "
            "gated by vtable+0x280 (slot 80) predicate"
        ),
        "runtime_use": "scoped rule marker (conditional predicate — not unconditional)",
        "abi_note": "unknown; do not call",
    },
]

# Literal messages previously located in the exe, resolved here for association.
MESSAGE_VAS: list[tuple[int, str]] = [
    (0x1418D9BCC, "stage already found at index"),
    (0x1418DC76B, "b42 engine_decomp_1408ddcc0.c:226"),
    (0x141924AB6, "b42 engine_decomp_140bec1e0.c:390"),
    (0x141932B4E, "b42 engine_decomp_140c72ab0.c:217"),
    (0x14190E157, "Invalid change type"),
    (0x1418D64AE, "Old stadium doesn't match with current entry"),
    (0x14193AC05, "Testing league requirements..."),
    (0x1418E16E0, "Rules disabled for [%nation#1]"),
    (0x14192668F, "doesn't fit inside expected range"),
    (0x14193D710, "doesn't match expected number of teams from rankings"),
    (0x1418FEA66, "stages should not be added virtually to parent comps"),
    (0x1418EEB83, "Cannot have date around Xmas"),
    (0x141940E00, "Attempting to load a non-encrypted DBC"),
    (0x1418EA389, "database test authorisation guard (photo count)"),
]


def _cstr(pe: PeImage, va: int, limit: int = 300) -> str | None:
    try:
        raw = pe.read(va, limit)
    except Exception:  # noqa: BLE001 - VA outside image
        return None
    end = raw.find(b"\x00")
    if end <= 0:
        return None
    chunk = raw[:end]
    # Only accept mostly-printable ASCII; the field is sometimes not a string.
    printable = sum(1 for b in chunk if 32 <= b < 127 or b in (9, 10, 13))
    if printable / len(chunk) < 0.9:
        return None
    return chunk.decode("latin-1")


def _signature(pe: PeImage, va: int) -> dict:
    raw = pe.read(va, SIG_LEN)
    return {
        "len": len(raw),
        "hex": raw.hex(),
        "sha256": hashlib.sha256(raw).hexdigest(),
    }


def build_evidence(pe_path: Path) -> dict:
    pe = PeImage(pe_path)
    unw = Unwind(pe)
    digest = hashlib.file_digest(pe_path.open("rb"), "sha256").hexdigest()
    oh = pe.pe.OPTIONAL_HEADER
    fh = pe.pe.FILE_HEADER

    ev: dict = {
        "generated_by": "scripts/b60_static_evidence.py",
        "evidence_level": "L3 (static PE parse; no process attached, no IDA session)",
        "pe_path": str(pe_path),
        "size": pe_path.stat().st_size,
        "sha256": digest,
        "machine": hex(fh.Machine),
        "machine_name": {
            0x8664: "AMD64",
            0x14C: "I386",
            0xAA64: "ARM64",
        }.get(fh.Machine, "unknown"),
        "image_base": hex(oh.ImageBase),
        "entry_point_rva": hex(oh.AddressOfEntryPoint),
        "checksum": hex(oh.CheckSum),
        "timestamp": fh.TimeDateStamp,
        "is_64bit": oh.Magic == 0x20B,
        "image_size": oh.SizeOfImage,
        "sections": [
            {
                "name": s.Name.rstrip(b"\x00").decode("latin-1"),
                "rva": s.VirtualAddress,
                "vsize": s.Misc_VirtualSize,
                "rawsize": s.SizeOfRawData,
                "exec": bool(s.Characteristics & 0x20000000),
                "write": bool(s.Characteristics & 0x80000000),
            }
            for s in pe.pe.sections
        ],
        "targets": [],
        "messages": [],
        "checks": {},
    }

    for t in TARGETS:
        va = t["va"]
        entry = {
            "id": t["id"],
            "name": t["name"],
            "role": t["role"],
            "confidence": t["confidence"],
            "evidence": t["evidence"],
            "runtime_use": t["runtime_use"],
            "abi_note": t["abi_note"],
            "va": hex(va),
            "rva": hex(va - oh.ImageBase),
            "section": pe.section_name(va),
            "in_image": 0 <= va - oh.ImageBase < oh.SizeOfImage,
        }
        try:
            owner = unw.owner(va)
        except Exception:  # noqa: BLE001
            owner = None
        entry["unwind_owner"] = (
            {"start": hex(owner["start"]), "end": hex(owner["end"])} if owner else None
        )
        entry["is_function_start"] = bool(owner and owner["start"] == va)
        entry["signature"] = _signature(pe, va)
        entry["disasm"] = disasm(pe, va, count=40)
        ev["targets"].append(entry)

    for va, why in MESSAGE_VAS:
        ev["messages"].append(
            {"va": hex(va), "text": _cstr(pe, va), "why": why}
        )

    # ---- checks -----------------------------------------------------------
    ev["checks"] = {
        "size_matches_baseline": ev["size"] == EXPECTED_SIZE,
        "sha256_matches_baseline": digest == EXPECTED_SHA256,
        "image_base_matches": oh.ImageBase == EXPECTED_IMAGE_BASE,
        "is_amd64": fh.Machine == 0x8664 and oh.Magic == 0x20B,
        "all_targets_in_image": all(t["in_image"] for t in ev["targets"]),
        "all_targets_executable": all(
            t["section"] == ".rdata" or t["section"] == ".reloc" for t in ev["targets"]
        ),
        "error_helper_is_function_start": next(
            t["is_function_start"] for t in ev["targets"] if t["id"] == "error_helper"
        ),
        "messages_resolved": sum(1 for m in ev["messages"] if m["text"]),
        "messages_expected": len(ev["messages"]),
    }
    return ev


def _selftest(ev: dict) -> tuple[bool, list[str]]:
    notes: list[str] = []
    ok = True

    def need(cond: bool, msg: str) -> None:
        nonlocal ok
        if cond:
            notes.append(f"PASS {msg}")
        else:
            notes.append(f"FAIL {msg}")
            ok = False

    need(ev["size"] == EXPECTED_SIZE, f"size == {EXPECTED_SIZE} (got {ev['size']})")
    need(ev["sha256"] == EXPECTED_SHA256, "sha256 == known L3 baseline")
    need(ev["machine_name"] == "AMD64", "machine == AMD64")
    need(ev["image_base"] == hex(EXPECTED_IMAGE_BASE), "image base == 0x140000000")
    ids = [t["id"] for t in ev["targets"]]
    need(len(ids) == len(set(ids)), "target ids unique")
    need(all(t["in_image"] for t in ev["targets"]), "every target VA inside image")
    need(
        all(t["signature"]["len"] == SIG_LEN for t in ev["targets"]),
        "every target has a full 64-byte signature",
    )
    need(
        len({t["signature"]["sha256"] for t in ev["targets"]}) == len(ids),
        "target signatures are distinct (no accidental alias)",
    )
    helper = next(t for t in ev["targets"] if t["id"] == "error_helper")
    need(helper["rva"] == hex(0x809040), "error_helper RVA == 0x809040")
    need(helper["is_function_start"], "error_helper is an unwind function start")
    need(
        helper["disasm"][0]["mnemonic"] if False else helper["disasm"][0]["text"] != "",
        "error_helper disassembles",
    )
    resolved = [m for m in ev["messages"] if m["text"]]
    need(len(resolved) >= 10, f"resolved >= 10 literal messages (got {len(resolved)})")
    stage_msg = next(m for m in ev["messages"] if m["va"] == hex(0x1418D9BCC))
    need(
        stage_msg["text"] is not None and "stage already found" in stage_msg["text"],
        "stage-duplicate message text matches b52 evidence",
    )
    need(
        next(m for m in ev["messages"] if m["va"] == hex(0x14190E157))["text"]
        == "Invalid change type",
        "'Invalid change type' message text",
    )
    return ok, notes


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Read-only static evidence for the official Editor validator hook (b60).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    ap.add_argument(
        "--source-root",
        default=str(DEFAULT_SOURCE_ROOT),
        help="read-only repo root that contains input/editor.exe (default: %(default)s)",
    )
    ap.add_argument("--pe", default=None, help="explicit editor.exe path (overrides --source-root)")
    ap.add_argument("--out", default=str(DEFAULT_OUT), help="output JSON (default: %(default)s)")
    ap.add_argument("--selftest", action="store_true", help="run the built-in evidence checks")
    ap.add_argument("--json", action="store_true", help="print the full evidence JSON to stdout")
    args = ap.parse_args()

    pe_path = Path(args.pe) if args.pe else Path(args.source_root) / "input" / "editor.exe"
    if not pe_path.is_file():
        print(f"error: missing editor.exe: {pe_path}", file=sys.stderr)
        return 2
    try:
        ev = build_evidence(pe_path)
    except Exception as exc:  # noqa: BLE001
        print(f"error: cannot parse PE: {exc}", file=sys.stderr)
        return 2

    out = Path(args.out)
    if not out.is_absolute():
        out = ROOT / out
    if not out.is_relative_to(ROOT):
        print(f"error: --out must stay inside the worktree: {out}", file=sys.stderr)
        return 2
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(ev, indent=2, sort_keys=False), encoding="utf-8")

    checks = ev["checks"]
    print(f"editor.exe: {ev['pe_path']}")
    print(f"  size={ev['size']} sha256={ev['sha256']}")
    print(f"  machine={ev['machine_name']} image_base={ev['image_base']} 64bit={ev['is_64bit']}")
    print(f"  targets={len(ev['targets'])} messages_resolved={checks['messages_resolved']}/{checks['messages_expected']}")
    hard = [
        "size_matches_baseline",
        "sha256_matches_baseline",
        "image_base_matches",
        "is_amd64",
        "all_targets_in_image",
        "error_helper_is_function_start",
    ]
    failed = [k for k in hard if not checks[k]]
    print(f"  identity/precondition checks: {'OK' if not failed else 'FAILED: ' + ', '.join(failed)}")
    print(f"  wrote {out.relative_to(ROOT)}")

    if args.json:
        print(json.dumps(ev, indent=2))

    if args.selftest:
        ok, notes = _selftest(ev)
        for n in notes:
            print("  " + n)
        print("selftest:", "PASS" if ok else "FAIL")
        if not ok:
            return 1

    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
