"""Dump linear disassembly of the function(s) that carry editor resource-root
evidence into reports/editor_gen/b39_evidence/ (workspace only, read-only PE).

    python -I scripts/editor_b39_dump.py 0x1407EF8F0 0x14365DD30
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from editor_pe_disasm import PE, disasm  # noqa: E402

OUT = ROOT / "reports" / "editor_gen" / "b39_evidence"


def dump(pe: PE, va: int) -> Path:
    span = pe.func(va)
    if span is None:
        raise SystemExit(f"{va:#x}: no unwind record covers this VA")
    start, end = span
    rows = disasm(pe, start, end)
    name = OUT / f"disasm_{start:X}.txt"
    lines = [f"=== {start:#x}..{end:#x}  ({end - start} bytes, {len(rows)} insns) ==="]
    for r in rows:
        lines.append(f" {r['va']}  {r['bytes']:<22s} {r['text']:<46s} {r['note']}")
    name.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{start:#x}..{end:#x} -> {name.relative_to(ROOT)}")
    return name


def main() -> int:
    pe = PE(ROOT / "input" / "editor.exe")
    for arg in sys.argv[1:]:
        dump(pe, int(arg, 16))
    return 0


if __name__ == "__main__":
    sys.exit(main())
