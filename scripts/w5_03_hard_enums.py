#!/usr/bin/env python3
"""W5-03 Part B: static-only audit of the 15 hard enums from ext3_hard_enums_l3.json.

No IDA database is opened and no process is executed. Only read-only byte scans
of editor.exe / FMF / schema JSON / already extracted decompiled .c text.
"""
from __future__ import annotations

import re
from pathlib import Path

import fm27_config as cfg
import w5_03_schema_loader as sl

HARD_TARGETS = ["Posi", "crrp", "mdbj", "mdjc", "mdjz", "mdnj", "mj+c", "nprl", "ovrl", "subs"]
SCAN_FILES = [cfg.EDITOR_FORMAT_FMF, cfg.EDITOR_FMF, cfg.EDITOR_EXE,
              cfg.DB_DIR / "lang_db.dat", cfg.DB_DIR / "lang_db_general.dat"]
C_DIRS = [cfg.SCRATCH_DIR / "ext2_l3_semantics/out/ida/funcs",
          cfg.SCRATCH_DIR / "ext3_deep_closure/out/ida/funcs"]


def _owner(row):
    for o in row.get("owners", []):
        call = o.get("registrar_call") or {}
        if call.get("registered_code_int") == row.get("code_int"):
            return o, call
    o = row[0] if row.get("owners") else {}
    return o, (o.get("registrar_call") or {})


def _hook(row):
    """Runtime Frida target: precise VA + structure offsets where exhaustive."""
    owner, call = _owner(row)
    site = (owner.get("site") or "").lower().lstrip("0x")
    fn = (owner.get("owner") or "").lower().lstrip("0x")
    reg = (call.get("registrar") or "").lower().lstrip("0x")
    return dict(
        target_function_va=("0x140" + fn[3:]) if len(fn) >= 8 else fn or None,
        registrar_va=("0x140" + reg[3:]) if len(reg) >= 8 else reg or None,
        immediate_site_va=("0x140" + site[3:]) if len(site) >= 8 else site or None,
        image_base="0x140000000",
        hook_point="hook registrar on entry (RCX=enum registry object, RDX=int32 enum code, R8=source/list), "
                   "read [rcx] vtbl, RCX+0x08 list head, +0x10 count, +0x18 capacity; "
                   "each entry {int32 code, int32 id, UTF-16* label, uint64 name_ptr} stride 0x18",
        enum_code=row["code"], enum_code_int=row["code_int"],
        note="Runtime capture requires explicit authorization; dump the registry after the call and never write outside the sandbox",
    )


def _static_scan(code):
    """Find literal code bytes / strings in read-only sources and decompiled text."""
    hits = []
    needle = code.encode("latin-1")
    for path in SCAN_FILES:
        try:
            data = path.read_bytes()
        except OSError:
            continue
        n = data.count(needle)
        if n:
            hits.append(dict(path=str(path), kind="binary_literal", occurrences=n,
                             note="raw bytes; enum values not implied"))
    for folder in C_DIRS:
        if not folder.is_dir():
            continue
        for p in folder.rglob("*.c"):
            try:
                text = p.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            if code in text:
                lines = [i + 1 for i, line in enumerate(text.splitlines()) if code in line]
                hits.append(dict(path=str(p), kind="decompiled_text", lines=lines[:20]))
    return hits


def build_hard_audit(inputs, dictionary):
    rows = inputs["hard_enums"]
    out = []
    for row in rows["rows"]:
        code = row["code"]
        verdict = row["verdict"]
        already = verdict == "l3_int_mapping_extracted"
        mapping = row.get("int_mapping")
        target = HARD_TARGETS if code in HARD_TARGETS else None
        rec = dict(
            code=code, code_int=row["code_int"],
            verdict=verdict,
            status=("static_mapping_extracted" if already else "runtime_capture_required"),
            in_10_target_set=bool(target),
            xml_state=row.get("xml_state"),
            fm24_status=row.get("fm24_status"), fm24_value_count=row.get("fm24_value_count"),
            int_mapping=mapping,
            static_scan_hits=_static_scan(code),
            evidence_level="L3" if already else "L3 registrar only / L4 dynamic unresolved",
            runtime_hook=_hook(row) if not already else None,
        )
        # Attempt schema enum table lookup by exact table id (read-only evidence).
        for key, e in inputs["schema"]["enums"].items():
            if key.split("::")[-1].strip() == code and e.get("values"):
                rec["schema_enum_table"] = key
                rec["schema_enum_values"] = e["values"]
                rec["status"] = "static_mapping_extracted"
                rec["evidence_level"] = "L1 XML enum table + L2 schema diff"
                break
        out.append(rec)
    hard = [r for r in out if r["in_10_target_set"]]
    unresolved = [r for r in out if r["status"] != "static_mapping_extracted"]
    return dict(
        schema_version=1, generated_by="w5_03_hard_enums",
        source_report=str(cfg.REPORTS_DIR / "ext3_hard_enums_l3.json"),
        enums_total=len(out), hard_target_count=len(hard),
        verdict_counts=dict(static_mapping_extracted=len(out) - len(unresolved),
                            runtime_capture_required=len(unresolved)),
        hard_target_coverage=sum(bool(r["runtime_hook"] or r["int_mapping"] or r.get("schema_enum_values")) for r in hard),
        rows=out,
        runtime_targets=[r["runtime_hook"] for r in unresolved],
    )
