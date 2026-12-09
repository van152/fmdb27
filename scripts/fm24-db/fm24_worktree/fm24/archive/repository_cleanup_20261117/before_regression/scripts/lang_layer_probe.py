#!/usr/bin/env python3
"""Re-run probe for the lang_update_db.dat language-update layer.

Read-only. Validates the container inventory, the per-table row grammars
against every language file, the client table_8 language model, and the
merged (update + optional base) club/stadium name join.

Usage: python -I scripts/lang_layer_probe.py [--db-dir DIR] [--base-lang-db FILE]
"""
from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from lang_update_layer import (  # noqa: E402
    LangUpdateLayer,
    TABLE_GRAMMARS,
    grammar_walk,
    language_label,
    LANGUAGE_LABELS,
    LANGUAGE_ORDINALS as LANGUAGE_LABELS_ORDERED,
)


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--db-dir", type=Path, default=None)
    ap.add_argument("--base-lang-db", type=Path, default=None)
    args = ap.parse_args()
    layer = LangUpdateLayer(args.db_dir)

    langs = layer.language_ids()
    tids = layer.table_ids()
    print(f"container: {len(layer.layout['entries'])} entries, "
          f"{len(langs)} languages x {len(tids)} tables + person_names")
    print("languages:", ", ".join(f"{l}={language_label(l)}" for l in langs))

    total = ok = 0
    fails = []
    for tid in sorted(TABLE_GRAMMARS):
        for lid in langs:
            try:
                raw = layer.payload(f"{lid}_{tid}")
            except KeyError:
                continue
            total += 1
            if grammar_walk(raw, tid) is not None:
                ok += 1
            else:
                n = struct.unpack_from("<I", raw, 8)[0]
                fails.append((lid, tid, n))
    print(f"grammar walk: {ok}/{total} files exact")
    if fails:
        print("fails:", fails)

    # client table_8 cross-check: row ordinal -> language name
    order = []
    try:
        raw8 = layer._client_payload(8)
        n8 = struct.unpack_from("<I", raw8, 8)[0]
        # order check: each ordinal's English name must appear (as
        # [u32 len][ascii]) strictly after the previous one
        cursor = 12
        misses = []
        for ordinal, name in enumerate(LANGUAGE_LABELS_ORDERED, start=1):
            pat = struct.pack("<I", len(name)) + name.encode("utf-8")
            i = raw8.find(pat, cursor)
            if i < 0:
                misses.append((ordinal, name))
            else:
                cursor = i + len(pat)
        print(f"client table_8: {n8} languages; ordinal-name order check "
              f"misses: {misses if misses else 'none'}")
    except (OSError, KeyError, ValueError) as exc:
        print("client table_8 unavailable:", exc)

    if args.base_lang_db:
        import modding_read_dbdat as dbdat
        data, layout = dbdat._read_archive(args.base_lang_db)
        ent = {e["path"]: e for e in layout["entries"]}
        from lang_update_layer import TABLE_GRAMMARS as G
        for tid in (3, 21, 25, 9):
            try:
                raw = data and dbdat._decompress_entry(
                    data, layout["data_base"],
                    ent[f"lang_db/1000002_{tid}.dat"])
            except KeyError:
                continue
            n = struct.unpack_from("<I", raw, 8)[0]
            w = grammar_walk(raw, tid)
            print(f"base lang_db 1000002_{tid}: count={n} "
                  f"walk={'ok' if w is not None else 'FAIL'} rows={len(w) if w else 0}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
