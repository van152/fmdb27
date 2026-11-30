#!/usr/bin/env python3
"""Targeted FM27 people reader decompilation on an isolated IDA database copy."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fm27_config as cfg

WORK_DIR = cfg.ROOT / "scratch/ext1_people/reader_probe"
WORK_I64 = WORK_DIR / "fm27_editor_work.i64"
OUT_DIR = WORK_DIR / "out"
ROOTS = [
    0x140D6BDD0, 0x140D6E370, 0x140D68380,
    0x140CB1C20, 0x140BFAD60, 0x140CFA520,
    0x1414A0110, 0x141510FF0, 0x140CE4080,
    0x140CFB1E0, 0x14150D4C0, 0x140CFBCE0, 0x1415069E0,
    0x140C38DB0, 0x140F33050, 0x14071314D,
    0x140CB0E50, 0x140D527E0, 0x1415064C0, 0x14109EB30, 0x140CFA3C0,
    0x140D50C40, 0x140CAEE00, 0x140D28550, 0x140F20190, 0x140BF7840,
    0x140001A00, 0x140777D50, 0x140777A70,
    0x1415B8E00, 0x140C41D6E, 0x1415BAB60, 0x1415ABF10, 0x1415AC190,
    0x140D53A50, 0x140D52A40, 0x140CB1C20, 0x140CB0FC0, 0x14109F3A0, 0x140CFA520,
    0x140F211A0, 0x140D2B3D0, 0x1415BB886, 0x1415034A3, 0x140DCA3F3,
    0x141506110, 0x1415CCAC0, 0x14183C210, 0x14183CB70,
    0x1415BCB90, 0x1413C1050, 0x1415B9EA0, 0x14183CD90,
    0x1415B9240, 0x1415CCC50, 0x14183C0C0, 0x1415B9D20,
    0x1415AC2A0, 0x1415AD200, 0x140D4FC20,
    0x140D28770, 0x140D28B2D, 0x140EED9AF, 0x1413C40A0,
    0x140C4AAA0, 0x140DB3B01, 0x1405F3F78, 0x140732296, 0x140ED32AF, 0x140F20AED,
    0x140C41A00, 0x140C41DF0, 0x140F01BB0, 0x140FC8135,
    0x1414206D0, 0x140D28770, 0x140D28B2D,
    0x1415053B0, 0x140777900, 0x141405F20, 0x140D49C30, 0x140D2AA90,
    0x14133FDD0, 0x141820370, 0x1415EE9E0, 0x141013E20,
    0x140FCA710, 0x140ED3040, 0x1415F0CF0, 0x140777790,
    0x1415BDD30, 0x140FC8DF0, 0x1415A9940, 0x1415C2F10, 0x1415C0E80,
    0x1408A0670, 0x141594AD0, 0x1415AAB20, 0x14156BAB0, 0x1415D6210,
    0x1415C14C0, 0x1415C1660, 0x1415C1740, 0x1415C21A0,
    0x1415C2030, 0x1415C1F10, 0x1415C1820, 0x14156C150, 0x1415A9590,
    0x140791530, 0x1415D57D0, 0x141415130, 0x141529F20, 0x14156D7E0,
    0x1413F6EC0, 0x141400F60, 0x14156AA90, 0x14156E5B0, 0x14156E060, 0x14156E9D0,
    0x1413F72E0, 0x141400DB0, 0x14156EBC0,
    0x1407919A0, 0x14077DFF0, 0x14078F610, 0x1408C0B80, 0x140147940,
    0x140FD9B90, 0x140FD78E0, 0x140F80350, 0x140F7E950, 0x140CB4F70,
    0x140C3A190, 0x140C3C9E0, 0x140C0B550, 0x140BF7AF0,
    0x140CB7890, 0x140CB32C0, 0x140CC58E0, 0x140F2A780,
    0x140C09F10,
]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(4 << 20), b""):
            h.update(block)
    return h.hexdigest()


def ensure_copy() -> None:
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    if not WORK_I64.is_file() or WORK_I64.stat().st_size != cfg.SRC_EDITOR_I64.stat().st_size:
        tmp = WORK_I64.with_suffix(".copying.i64")
        shutil.copy2(cfg.SRC_EDITOR_I64, tmp)
        tmp.replace(WORK_I64)


def run(selftest: bool = False, roots: list[int] | None = None) -> int:
    ensure_copy()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(cfg.IDA_LIB_DIR))
    import idapro
    import ida_auto
    import ida_bytes
    import ida_funcs
    import ida_hexrays
    import ida_nalt

    rc = idapro.open_database(str(WORK_I64), False)
    if rc:
        raise RuntimeError(f"idapro.open_database returned {rc}")
    records = []
    try:
        ida_auto.enable_auto(False)
        if not ida_hexrays.init_hexrays_plugin():
            raise RuntimeError("Hex-Rays initialization failed")
        for va in roots or ROOTS:
            rec = {"va": hex(va), "input_path": str(cfg.EDITOR_EXE), "ok": False}
            try:
                fn = ida_funcs.get_func(va)
                target = fn.start_ea if fn else va
                rec["function_start"] = hex(target) if fn else None
                rec["function_end"] = hex(fn.end_ea) if fn else None
                cf = ida_hexrays.decompile(target, flags=ida_hexrays.DECOMP_NO_WAIT)
                if cf is None:
                    cf = ida_hexrays.decompile(target)
                if cf is None:
                    raise RuntimeError("decompile returned None")
                text = str(cf)
                path = OUT_DIR / f"{target:x}.c"
                path.write_text(text, encoding="utf-8")
                rec.update(
                    ok=True,
                    file=str(path),
                    sha256=hashlib.sha256(text.encode("utf-8")).hexdigest(),
                    lines=text.count("\n") + 1,
                    callees=sorted(set(f"0x{int(x, 16):x}" for x in
                                       re.findall(r"\bsub_([0-9A-Fa-f]+)\s*\(", text))),
                    stream_calls=[line.strip() for line in text.splitlines()
                                  if re.search(r"\+\s*40(?:LL|\))?\)", line) or "+ 40LL" in line],
                )
            except Exception as exc:
                rec["error"] = str(exc)
            records.append(rec)
            print(f"{hex(va)} ok={rec['ok']} lines={rec.get('lines', 0)}", flush=True)
        doc = {
            "schema_version": 1,
            "evidence_level": "L3",
            "binary": str(cfg.EDITOR_EXE),
            "binary_sha256": sha256(cfg.EDITOR_EXE),
            "ida_copy": str(WORK_I64),
            "ida_copy_sha256": sha256(WORK_I64),
            "functions": records,
        }
        (OUT_DIR / "reader_probe.json").write_text(json.dumps(doc, indent=2), encoding="utf-8")
    finally:
        idapro.close_database(False)
    ok = all(r["ok"] for r in records)
    print(f"reader probe {'PASS' if ok else 'PARTIAL'}", flush=True)
    return 0 if ok and (selftest or True) else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--roots", nargs="*", type=lambda s: int(s, 0))
    args = ap.parse_args()
    try:
        return run(args.selftest, args.roots)
    except Exception as exc:
        print(f"FATAL: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
