#!/usr/bin/env python3
"""Read-only census of direct x86-64 call sites in editor.exe unwind functions.

Scans PE exception-directory RUNTIME_FUNCTION ranges (no IDA database) and
reports functions containing a direct CALL to each requested VA. It does not
interpret indirect/vtable calls and cannot prove dynamic reachability.

Examples:
  py -V:3.12 -I scripts/b43_pe_callers.py 0x140fe3f20 0x140fe43b5
  py -V:3.12 -I scripts/b43_pe_callers.py --json tmp_b43/callers.json 0x140fe3f20

Exit codes: 0 = scan completed, 2 = usage / fatal input error.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("targets", nargs="+", help="target VAs in hex")
    ap.add_argument("--pe", default="input/editor.exe", help="read-only PE input (default: input/editor.exe)")
    ap.add_argument("--json", help="optional JSON output path, restricted to the workspace")
    args = ap.parse_args(argv)

    try:
        import capstone
        from b38_pe_common import PeImage, Unwind

        pe_path = Path(args.pe)
        if not pe_path.is_absolute():
            pe_path = ROOT / pe_path
        if not pe_path.is_file():
            raise FileNotFoundError(pe_path)
        targets = [int(text, 16) for text in args.targets]
        pe = PeImage(pe_path)
        unwind = Unwind(pe)
        md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        md.detail = True
        hits = {target: [] for target in targets}
        scanned_functions = 0
        scanned_bytes = 0
        for start_rva, end_rva, _unwind_rva in unwind.records:
            start, end = pe.base + start_rva, pe.base + end_rva
            raw = pe.read(start, end - start)
            if len(raw) != end - start:
                continue
            scanned_functions += 1
            scanned_bytes += len(raw)
            for ins in md.disasm(raw, start):
                if ins.mnemonic != "call" or not ins.operands:
                    continue
                op = ins.operands[0]
                if op.type == capstone.x86.X86_OP_IMM and op.imm in hits:
                    owner = unwind.owner(ins.address)
                    hits[op.imm].append({
                        "call_va": ins.address,
                        "owner_start": owner["start"] if owner else None,
                        "owner_end": owner["end"] if owner else None,
                        "section": pe.section_name(ins.address),
                    })

        result = {
            "script": "scripts/b43_pe_callers.py",
            "input": str(pe_path.relative_to(ROOT)) if pe_path.is_relative_to(ROOT) else str(pe_path),
            "image_base": hex(pe.base),
            "scan_method": "Capstone direct CALL immediate scan in PE exception-directory RUNTIME_FUNCTION ranges",
            "indirect_calls_included": False,
            "scanned_functions": scanned_functions,
            "scanned_code_bytes": scanned_bytes,
            "targets": {hex(target): hits[target] for target in targets},
        }
        if args.json:
            out = Path(args.json)
            if not out.is_absolute():
                out = ROOT / out
            out = out.resolve()
            if not out.is_relative_to(ROOT):
                raise ValueError("--json must stay within the workspace")
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(result, indent=2), encoding="utf-8")
        for target in targets:
            rows = hits[target]
            print(f"{target:#x}: {len(rows)} direct caller(s)")
            for row in rows:
                print(f"  {row['call_va']:#x} in {row['owner_start']:#x}..{row['owner_end']:#x} [{row['section']}]")
        print(f"scanned {scanned_functions} functions / {scanned_bytes:,} bytes")
        if args.json:
            print(f"wrote {out}")
        return 0
    except (OSError, ValueError, ImportError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
