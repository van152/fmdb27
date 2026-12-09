#!/usr/bin/env python3
"""b38: rebuild an IDA database for editor.exe with IDA 9.4 idalib (worktree copy only).

Read-only w.r.t. the game: the input is a *copy* of ``input/editor.exe`` placed
inside the worktree (``tmp_b38/editor.exe``).  The new database is written to
``ida/editor_rebuild.i64`` (``ida/`` is a junction to the shared IDA directory;
that is the agreed output location for this round).  The broken ``ida/editor.i64``
is never touched.

Stages (each logged, so a later failure is attributable):

1. copy + hash verification of the input binary
2. idalib init   (``idapro.init_library``)
3. new database  (``idapro.open_database`` with ``-o<idb>``)
4. auto-analysis (``ida_auto.auto_wait``)
5. census        (functions / named / xref edges / segments)
6. save          (``idapro.close_database(save=True)``)

Usage:
    set IDADIR=<ida-root> Professional 9.4
    python -I scripts/b38_ida_rebuild.py [--timeout 5400] [--stage-hook none]

Exit codes: 0 = database rebuilt and censused, 1 = analysis ran but census/save
degraded, 2 = usage/fatal (input missing, idalib unavailable).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "input" / "editor.exe"
TMPDIR = ROOT / "tmp_b38"
COPY = TMPDIR / "editor.exe"
IDB = ROOT / "ida" / "editor_rebuild.i64"
LOG = ROOT / "logs" / "b38_ida_rebuild.log"
OUT_JSON = ROOT / "reports" / "editor_gen" / "editor_rebuild_census.json"

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

_T0 = time.time()
_LOG_FH = None


def log(msg: str) -> None:
    line = f"[{time.time() - _T0:8.1f}s] {msg}"
    print(line, flush=True)
    if _LOG_FH is not None:
        _LOG_FH.write(line + "\n")
        _LOG_FH.flush()


def sha256(path: Path) -> str:
    return hashlib.file_digest(path.open("rb"), "sha256").hexdigest()


def main() -> int:
    global _LOG_FH
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", default=str(SRC), help="input binary (default input/editor.exe)")
    ap.add_argument("--idb", default=str(IDB), help="output IDA database")
    ap.add_argument("--no-auto", action="store_true", help="skip auto-analysis (loader only)")
    ap.add_argument("--log", default=str(LOG))
    args = ap.parse_args()

    LOG.parent.mkdir(parents=True, exist_ok=True)
    _LOG_FH = LOG.open("w", encoding="utf-8")
    idb = Path(args.idb)
    src = Path(args.source)
    result = {
        "script": "scripts/b38_ida_rebuild.py",
        "source": str(src.relative_to(ROOT)) if src.is_relative_to(ROOT) else str(src),
        "idb": str(idb),
        "idb_relative": "ida/" + idb.name,
        "started": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "stages": [],
        "status": "unknown",
    }

    def stage(name: str, note: str = "", **kw) -> None:
        entry = {"stage": name, "t": round(time.time() - _T0, 1), "note": note}
        entry.update(kw)
        result["stages"].append(entry)
        log(f"STAGE {name}: {note}")

    # ---- 1. copy ---------------------------------------------------------
    if not src.exists():
        stage("input-missing", str(src))
        result["status"] = "fatal:input-missing"
        _write(result)
        return 2
    TMPDIR.mkdir(parents=True, exist_ok=True)
    src_hash = sha256(src)
    if not COPY.exists() or sha256(COPY) != src_hash:
        shutil.copy2(src, COPY)
    copy_hash = sha256(COPY)
    result["source_sha256"] = src_hash
    result["copy_sha256"] = copy_hash
    result["copy_matches"] = src_hash == copy_hash
    stage("copy", f"{COPY.relative_to(ROOT)} size={COPY.stat().st_size}", sha256=copy_hash)
    if not result["copy_matches"]:
        result["status"] = "fatal:copy-hash-mismatch"
        _write(result)
        return 2

    if idb.exists():
        result["existing_idb"] = {"size": idb.stat().st_size, "sha256": sha256(idb)}
        stage("idb-exists", f"{idb} already present ({idb.stat().st_size} B) — leaving untouched",
              action="abort-to-avoid-overwrite")
        result["status"] = "skipped:idb-exists"
        _write(result)
        return 1

    # ---- 2. idalib -------------------------------------------------------
    # ``python -I`` ignores PYTHON* env vars, so the idalib python dir is added
    # explicitly (IDADIR itself is a plain env var and is honoured by idapro).
    ida_dir = os.environ.get("IDADIR") or r"<ida-root> Professional 9.4"
    idalib_py = Path(ida_dir) / "idalib" / "python"
    result["ida_dir"] = ida_dir
    if idalib_py.is_dir() and str(idalib_py) not in sys.path:
        sys.path.insert(0, str(idalib_py))
    stage("idalib-path", str(idalib_py), exists=idalib_py.is_dir())
    try:
        import idapro
    except Exception as exc:  # pragma: no cover - environment dependent
        stage("import-idapro-failed", repr(exc))
        result["status"] = "fatal:idalib-import"
        _write(result)
        return 2
    log(f"idalib library version: {idapro.get_library_version()}")
    result["idalib_version"] = str(idapro.get_library_version())
    result["ida_install_dir"] = str(idapro.get_ida_install_dir())
    stage("import-idapro", "ok")

    idb.parent.mkdir(parents=True, exist_ok=True)
    log(f"open_database({COPY}, run_auto_analysis={not args.no_auto}, args='-o{idb}')")
    try:
        rc = idapro.open_database(str(COPY), not args.no_auto, args=f"-o{idb}")
    except Exception as exc:
        stage("open-database-exception", repr(exc))
        result["status"] = "fatal:open-exception"
        _write(result)
        return 2
    log(f"open_database rc={rc}")
    result["open_rc"] = rc
    if rc != 0:
        stage("open-database-failed", f"rc={rc} ({idapro.error_description})")
        result["status"] = "fatal:open-rc" + str(rc)
        _write(result)
        return 2
    stage("open-database", "ok")

    # ---- 3/4. analysis ---------------------------------------------------
    import ida_auto

    if not args.no_auto:
        log("auto_wait() start")
        ida_auto.auto_wait()
        log("auto_wait() done")
        stage("auto-analysis", "auto_wait returned", auto_enabled=bool(ida_auto.auto_is_ok()))

    # Save *before* censusing: the analysis pass is the expensive part (13 min for
    # this 75 MB image), so a census bug must not be able to throw it away.
    try:
        idapro.close_database(save=True)
        stage("save", f"{idb} exists={idb.exists()} size={idb.stat().st_size if idb.exists() else 0}")
    except Exception as exc:
        stage("save-exception", repr(exc))
        result["status"] = "fatal:save"
        _write(result)
        return 2
    if not idb.exists():
        stage("save-missing", str(idb))
        result["status"] = "fatal:save-missing"
        _write(result)
        return 2
    result["idb_size"] = idb.stat().st_size
    result["idb_sha256"] = sha256(idb)

    rc = idapro.open_database(str(idb), False)
    log(f"reopen for census rc={rc}")
    if rc != 0:
        stage("reopen-failed", f"rc={rc}")
        result["status"] = "degraded:reopen"
        _write(result)
        return 1
    import ida_auto
    import ida_bytes
    import ida_funcs
    import ida_idp
    import ida_name
    import ida_segment
    import ida_nalt
    import idautils
    import idc
    stage("reopen", "census pass on the saved database")

    # ---- 5. census -------------------------------------------------------
    funcs = list(idautils.Functions())
    named = [f for f in funcs if not ida_name.get_name(f).startswith(("sub_", "nullsub_", "j_sub_"))]
    libfuncs = 0
    try:
        libfuncs = sum(1 for f in funcs if ida_funcs.is_libfunc(f))
    except Exception:
        pass
    segs = []
    for s in idautils.Segments():
        sg = ida_segment.getseg(s)
        segs.append({
            "name": ida_segment.get_segm_name(sg),
            "start": hex(sg.start_ea), "end": hex(sg.end_ea),
            "size": sg.end_ea - sg.start_ea,
            "perm": sg.perm,
            "type": sg.type,
        })
    # xref density: sample a fixed set of anchors + global edge count
    xref_edges = 0
    for ea in idautils.CodeRefsFrom(0, 0) if False else []:
        pass
    # global code-xref edge count over all function heads' instructions
    t_x = time.time()
    for f in funcs:
        for ea in idautils.FuncItems(f):
            for _ in idautils.CodeRefsFrom(ea, True):
                xref_edges += 1
    log(f"code-xref edges counted in {time.time() - t_x:.1f}s -> {xref_edges}")

    anchors = [0x144067A80, 0x144068C00, 0x1407C5A20, 0x141430CE0, 0x1414EB608,
               0x141758450, 0x1412162C0, 0x1419841B0, 0x141983F80]
    anchor_report = []
    for va in anchors:
        fn = ida_funcs.get_func(va)
        entry = {"va": hex(va), "in_function": bool(fn)}
        if fn:
            entry.update({"func": hex(fn.start_ea), "func_end": hex(fn.end_ea),
                          "name": ida_name.get_name(fn.start_ea),
                          "xrefs_to": sum(1 for _ in idautils.XrefsTo(fn.start_ea)),
                          "items": sum(1 for _ in idautils.FuncItems(fn.start_ea))})
        else:
            entry["bytes"] = ida_bytes.get_bytes(va, 8).hex() if ida_bytes.get_bytes(va, 8) else None
        anchor_report.append(entry)

    result["census"] = {
        "functions": len(funcs),
        "named_functions": len(named),
        "lib_functions": libfuncs,
        "code_xref_edges": xref_edges,
        "xref_edges_per_function": round(xref_edges / max(1, len(funcs)), 3),
        "segments": segs,
        "anchors": anchor_report,
        "file_type": _safe(lambda: idc.get_inf_attr(idc.INF_FILETYPE)),
        "proc": _safe(ida_idp.get_idp_name),
        "imagebase": _safe(lambda: hex(ida_nalt.get_imagebase())),
        "entry": _safe(lambda: [{"ord": e.ordinal, "va": hex(e.entry_ea), "name": e.name}
                               for e in idautils.Entries()]),
    }
    stage("census", f"funcs={len(funcs)} named={len(named)} edges={xref_edges}")

    # ---- 6. save ---------------------------------------------------------
    try:
        idapro.close_database(save=True)
        ok = idb.exists()
        stage("save", f"{idb} exists={ok} size={idb.stat().st_size if ok else 0}")
        result["idb_size"] = idb.stat().st_size if ok else 0
        result["idb_sha256"] = sha256(idb) if ok else None
        result["status"] = "ok" if ok else "degraded:save-missing"
    except Exception as exc:
        stage("save-exception", repr(exc))
        result["status"] = "degraded:save-exception"

    result["elapsed_s"] = round(time.time() - _T0, 1)
    _write(result)
    return 0 if result["status"] == "ok" else 1


def _safe(fn):
    """Run a census probe; a missing API in this IDA build must not kill the run."""
    try:
        return fn()
    except Exception as exc:  # pragma: no cover - version dependent
        return {"error": repr(exc)}


def _write(result: dict) -> None:
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    log(f"wrote {OUT_JSON.relative_to(ROOT)} status={result.get('status')}")


if __name__ == "__main__":
    raise SystemExit(main())
