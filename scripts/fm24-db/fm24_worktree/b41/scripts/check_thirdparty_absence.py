"""Third-party (FMRTE) decompilation contamination check for the open-source repo.

Scans every file under the repo tree for FMRTE reverse-engineering fingerprints
(observed class/file names, serializer/structure type names, namespace, runtime
memory-manipulation helper names). Any hit fails the check: such identifiers must
never leak from the clean-room notes into the MIT source package.

Read-only: opens files, writes only the JSON result path given via --output.
Exit code: 0 = PASS (0 hits), 1 = FAIL (hits found or scan error).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ROOT = ROOT / "opensource" / "repo"
DEFAULT_OUTPUT = ROOT / "opensource" / "thirdparty_absence_result.json"

# FMRTE decompilation fingerprints (cleanroom audit 2026-11-15):
# - Ajr/Ajo/Abv/Ahb/Ahn/Aea/Agg: FMRTE decompiled unit/class names (memory R/W, offsets, entities)
# - BackupSerializer / BackupManager / SaveGamePathStructure / PersonMemoryAddress:
#   FMRTE type names around save backup & memory addressing
# - memreader: FMRTE native interop helper
# - "Fmrte"/"FMRTE" word: namespace / product identifier
# Word-bounded, case-sensitive for type names; namespace/product match case-insensitive.
PATTERNS = {
    "fmrte_class_name": re.compile(r"\b(Ajr|Ajo|Abv|Ahb|Ahn|Aea|Agg)\b"),
    "fmrte_type_name": re.compile(
        r"\b(BackupSerializer|BackupManager|SaveGamePathStructure|PersonMemoryAddress)\b"
    ),
    "fmrte_native_helper": re.compile(r"\bmemreader\b"),
    "fmrte_namespace_or_product": re.compile(r"\bfmrte\b", re.IGNORECASE),
    "decompiled_cs_reference": re.compile(r"\b[A-Za-z_][A-Za-z0-9_]*\.cs\b"),
}


def looks_binary(data: bytes) -> bool:
    return b"\x00" in data


def scan(root: Path):
    files_scanned = 0
    binary_skipped = 0
    hits = []
    errors = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if ".git" in path.parts:
            continue
        try:
            data = path.read_bytes()
        except OSError as exc:
            errors.append({"file": str(path), "error": str(exc)})
            continue
        if looks_binary(data):
            binary_skipped += 1
            continue
        files_scanned += 1
        text = data.decode("utf-8", errors="replace")
        for name, pattern in PATTERNS.items():
            for match in pattern.finditer(text):
                line_no = text.count("\n", 0, match.start()) + 1
                line_start = text.rfind("\n", 0, match.start()) + 1
                line_end = text.find("\n", match.start())
                if line_end == -1:
                    line_end = len(text)
                hits.append(
                    {
                        "pattern": name,
                        "file": str(path.relative_to(root)),
                        "line": line_no,
                        "text": text[line_start:line_end].strip()[:200],
                    }
                )
    return files_scanned, binary_skipped, hits, errors


def main() -> int:
    ap = argparse.ArgumentParser(description="Check the open-source repo for FMRTE decompilation fingerprints.")
    ap.add_argument("--root", default=str(DEFAULT_ROOT), help="directory to scan (default: opensource/repo)")
    ap.add_argument("--output", default=str(DEFAULT_OUTPUT), help="JSON result path (default: opensource/thirdparty_absence_result.json)")
    args = ap.parse_args()

    root = Path(args.root)
    if not root.is_dir():
        print(f"FAIL: scan root is not a directory: {root}")
        return 1

    files_scanned, binary_skipped, hits, errors = scan(root)
    verdict = "PASS" if not hits and not errors else "FAIL"
    result = {
        "tool": "scripts/check_thirdparty_absence.py",
        "generated": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "root": str(root),
        "patterns": {name: pattern.pattern for name, pattern in PATTERNS.items()},
        "files_scanned": files_scanned,
        "binary_skipped": binary_skipped,
        "hit_count": len(hits),
        "error_count": len(errors),
        "hits": hits,
        "errors": errors,
        "verdict": verdict,
    }
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"{verdict}: scanned {files_scanned} text files ({binary_skipped} binary skipped), "
          f"hits={len(hits)}, errors={len(errors)} -> {out}")
    for hit in hits[:20]:
        print(f"  [{hit['pattern']}] {hit['file']}:{hit['line']}: {hit['text'][:120]}")
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
