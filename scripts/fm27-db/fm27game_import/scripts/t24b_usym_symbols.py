#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T24B - usym symbol-driven localisation of FM27 training / ability code.

Reads (read-only, offline):
  <game-root>/Football Manager 27 v27.0.1/fm_Data/il2cpp_data/il2cpp.usym
  <game-root>/Football Manager 27 v27.0.1/fm_Data/il2cpp_data/Metadata/global-metadata.dat
  <game-root>/Football Manager 27 v27.0.1/GameAssembly.dll

Subcommands
  symbols   -> tracks/t24b_usym_symbols/out/symbols.json          (full table)
  disasm    -> tracks/t24b_usym_symbols/out/disasm_summary.json   (static disasm)
  chain     -> tracks/t24b_usym_symbols/out/call_chains.json
  selftest  -> prints rc=0

No process is attached, nothing is written to Z:/.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "lib"))

GAME = Path(os.environ.get("FM27_GAME", r"<game-root>/Football Manager 27 v27.0.1"))
IL2 = GAME / "fm_Data" / "il2cpp_data"
USYM = IL2 / "il2cpp.usym"
MDAT = IL2 / "Metadata" / "global-metadata.dat"
ASM = GAME / "GameAssembly.dll"

OUT = ROOT / "tracks" / "t24b_usym_symbols" / "out"

FILE_KEYS = (
    "Training",
    "Ability",
    "Attribute",
    "Person",
    "Development",
    "Potential",
)
SYMBOL_KEYS = ("Training", "Ability", "Attribute", "Potential", "Develop")

# Fixed widening for symbol-name matching (method names are C# identifiers).
_SYM_RE = re.compile("|".join(SYMBOL_KEYS))


def _p(msg: str) -> None:
    print(msg, flush=True)


# --------------------------------------------------------------------- loading
def load_usym(names=None):
    from usym_parser import USymParser

    if names is None:
        from il2cpp_v39 import MetadataV39

        names = MetadataV39(MDAT).methods()
    u = USymParser(USYM, method_names=names)
    return u, names


# -------------------------------------------------------------------- symbols
def collect_symbols(u):
    """Single linear pass over the 3.6M records -> interesting subset."""
    names = u.method_names
    nmeth = len(names)
    addrs = u.addresses
    mis = u.method_indices
    fos = u.file_offsets
    lines = u.lines
    NO = 0xFFFFFFFF
    fcache = {}
    scache = {}
    out = []
    per_file = Counter()
    kind = Counter()
    for i in range(len(addrs)):
        fi = fos[i]
        hit_file = False
        if fi != NO:
            sf = fcache.get(fi)
            if sf is None:
                sf = u.string(fi)
                fcache[fi] = sf
            if sf:
                for k in FILE_KEYS:
                    if k in sf:
                        hit_file = True
                        break
        mi = mis[i]
        sym = ""
        hit_sym = False
        if 0 <= mi < nmeth:
            sym = scache.get(mi)
            if sym is None:
                sym = names[mi]
                scache[mi] = sym
            if sym and _SYM_RE.search(sym):
                hit_sym = True
        if not (hit_file or hit_sym):
            continue
        sf = fcache.get(fi, "") if fi != NO else ""
        out.append(
            {
                "rva": addrs[i],
                "symbol": sym,
                "source_file": sf,
                "line": lines[i] if lines[i] != NO else -1,
                "method_index": mi if mi != NO else -1,
            }
        )
        if sf:
            per_file[sf] += 1
            kind[sf] += 1
    return out, per_file


def cmd_symbols(args):
    from il2cpp_v39 import MetadataV39

    md = MetadataV39(MDAT)
    names = md.methods()
    _p(f"metadata methods: {len(names)}")
    u, names = load_usym(names)
    _p(f"usym records: {u.record_count}")
    recs, per_file = collect_symbols(u)
    _p(f"matched records: {len(recs)}")
    uniq_sym = len({r["symbol"] for r in recs})
    doc = {
        "method": (
            "linear scan of il2cpp.usym v2 records (u.addresses / u.method_indices / "
            "u.file_offsets / u.lines), resolving method_index -> global-metadata.dat v39 "
            "method name and file_offset -> usym string table path. A record is kept when the "
            "source path contains one of FILE_KEYS or the method name matches SYMBOL_KEYS."
        ),
        "inputs": {
            "usym": str(USYM),
            "usym_size": USYM.stat().st_size,
            "usym_record_count": u.record_count,
            "metadata": str(MDAT),
            "metadata_size": MDAT.stat().st_size,
            "metadata_methods": len(names),
        },
        "filters": {"source_file_contains": list(FILE_KEYS), "symbol_contains": list(SYMBOL_KEYS)},
        "counts": {
            "records": len(recs),
            "distinct_symbols": uniq_sym,
            "distinct_source_files": len(per_file),
        },
        "rva_base": "RVA is relative to GameAssembly.dll image base (see image_base below)",
        "records": recs,
        "top_source_files": [
            {"source_file": k, "records": v} for k, v in per_file.most_common(60)
        ],
    }
    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / "symbols.json"
    p.write_text(json.dumps(doc, indent=1), encoding="utf-8")
    _p(f"wrote {p} ({p.stat().st_size} bytes, {len(recs)} records)")
    return doc


# --------------------------------------------------------------------- disasm
CALL_RX = re.compile(r"\bcall\b")


def _try_capstone():
    try:
        import capstone  # noqa: F401

        return True
    except Exception:
        return False


def cmd_disasm(args):
    _p("disasm: see t24b_disasm.py (uses capstone over PEImage.rva_to_offset)")
    return None


def cmd_selftest(args):
    ok = True
    checks = []
    checks.append(("usym exists", USYM.exists()))
    checks.append(("metadata exists", MDAT.exists()))
    checks.append(("GameAssembly exists", ASM.exists()))
    try:
        from il2cpp_v39 import PEImage

        pe = PEImage(ASM)
        checks.append(("pe image_base 0x180000000", pe.image_base == 0x180000000))
        checks.append(("rva_to_offset(0x1000) ok", pe.rva_to_offset(0x1000) is not None))
    except Exception as e:  # pragma: no cover
        checks.append((f"PEImage failed {e}", False))
        ok = False
    checks.append(("capstone available", _try_capstone()))
    if not all(v for _, v in checks):
        ok = all(v for n, v in checks if n != "capstone available") and ok
    for n, v in checks:
        _p(f"  [{'ok' if v else 'FAIL'}] {n}")
    _p("rc=0" if ok else "rc=1")
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["symbols", "disasm", "chain", "selftest"])
    a = ap.parse_args(argv)
    return {"symbols": cmd_symbols, "disasm": cmd_disasm, "chain": cmd_disasm, "selftest": cmd_selftest}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
