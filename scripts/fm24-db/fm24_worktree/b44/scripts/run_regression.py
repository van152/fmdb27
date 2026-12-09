#!/usr/bin/env python3
"""FM24 modding workspace one-click regression suite (ji-23).

Runs every existing self-check of the workspace as read-only subprocesses
(`python -I`, existing scripts are invoked, never modified) and writes
reports/qa/REGRESSION_BASELINE.json plus a terminal PASS/FAIL/SKIP summary
with per-item duration. Missing inputs / unreachable game directory make an
item SKIP with a reason, never FAIL. On failure the first cause and the
re-run command are printed. Total runtime target: < 10 minutes.

Usage:
    python -I scripts/run_regression.py             # full suite
    python -I scripts/run_regression.py --only dbc_user_payload,save_toc
    python -I scripts/run_regression.py --list
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GAME_DATA = Path(r"<steam-lib>/steamapps/common/Football Manager 2024\data")
GAME_DB_DIR = GAME_DATA / "database" / "db" / "2430" / "2430_fm"
QA_DIR = ROOT / "reports" / "qa"
FMF_DIR = ROOT / "reports" / "editor_fmf"
DBC_DECODED = FMF_DIR / "dbc_decoded"
DBC_ENCODED = FMF_DIR / "dbc_encoded"
BASELINE_PATH = QA_DIR / "REGRESSION_BASELINE.json"

USER_DBC_STEMS = [
    "世界0.25", "世界0.25a", "世界0.26", "世界0.26.1", "世界0.26.2",
    "世界0.26.2-test", "世界0.3", "世界0.3.1", "世界0.3.2",
    "中国入欧洲", "工农杯", "英格兰入欧+无劳工证+12-5",
]
SAVE_SAMPLES_DIR = ROOT / "reports" / "save_decode" / "samples"


def game_dir_reachable() -> tuple[bool, str]:
    if not GAME_DATA.is_dir():
        return False, f"game data root not found: {GAME_DATA}"
    if not (GAME_DB_DIR / "client_db.dat").is_file():
        return False, f"client_db.dat not found: {GAME_DB_DIR}"
    return True, ""


def run_item_python(script: str, args: list[str], timeout: int) -> subprocess.CompletedProcess:
    """Run one existing workspace script in isolated mode, cwd=workspace root."""
    cmd = [sys.executable, "-I", str(ROOT / "scripts" / script), *args]
    return subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout)


def _read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _cmdline(script: str, args: list[str]) -> str:
    parts = ["python", "-I", f"D:\\tmp\\fm24\\scripts\\{script}", *args]
    return " ".join(parts)


# ---------------------------------------------------------------- item checks

def check_dbc_user_payload() -> tuple[str, str, str]:
    """12 user profiles: payload byte-exact via the canonical encoder run."""
    inputs = [DBC_DECODED / f"{stem}.json" for stem in USER_DBC_STEMS]
    missing = [str(p) for p in inputs if not p.is_file()]
    if missing:
        return "SKIP", f"missing decoded record JSON inputs: {missing[0]} (+{len(missing)-1} more)" if len(missing) > 1 else f"missing decoded record JSON input: {missing[0]}", ""
    out_dir = DBC_ENCODED / "regression_payload"
    proc = run_item_python("modding_encode_dbc.py",
                           [*map(str, inputs), "--output-dir", str(out_dir)], timeout=300)
    if proc.returncode != 0:
        return "FAIL", f"encoder exit {proc.returncode}", (proc.stderr or proc.stdout)[-1500:]
    index = _read_json(out_dir / "index.json")
    rows = {Path(row["input"]).stem: row for row in index}
    bad = [stem for stem in USER_DBC_STEMS
           if stem not in rows or rows[stem].get("status") != "encoded_and_redecoded"
           or not rows[stem].get("payload_byte_exact_to_source")]
    if bad:
        return "FAIL", f"payload byte-exact failed for: {bad[:3]}", json.dumps({b: rows.get(b, {}).get("error") for b in bad}, ensure_ascii=False)[:1500]
    return "PASS", f"{len(USER_DBC_STEMS)}/{len(USER_DBC_STEMS)} payload byte-exact (canonical mode)", ""


def check_dbc_user_wholefile() -> tuple[str, str, str]:
    """12 user profiles: whole-file byte-exact via --reuse-source-frame."""
    inputs = [DBC_DECODED / f"{stem}.json" for stem in USER_DBC_STEMS]
    missing = [str(p) for p in inputs if not p.is_file()]
    if missing:
        return "SKIP", f"missing decoded record JSON input(s): {missing[0]}", ""
    out_dir = DBC_ENCODED / "regression_reuse"
    proc = run_item_python("modding_encode_dbc.py",
                           [*map(str, inputs), "--reuse-source-frame",
                            "--output-dir", str(out_dir)], timeout=300)
    if proc.returncode != 0:
        return "FAIL", f"encoder exit {proc.returncode}", (proc.stderr or proc.stdout)[-1500:]
    index = _read_json(out_dir / "index.json")
    rows = {Path(row["input"]).stem: row for row in index}
    bad = [stem for stem in USER_DBC_STEMS
           if stem not in rows or not rows[stem].get("whole_file_byte_exact_to_source")]
    if bad:
        return "FAIL", f"whole-file byte-exact failed for: {bad[:3]}", json.dumps({b: rows.get(b, {}).get("error") for b in bad}, ensure_ascii=False)[:1500]
    return "PASS", f"{len(USER_DBC_STEMS)}/{len(USER_DBC_STEMS)} whole-file byte-exact (--reuse-source-frame)", ""


def _check_official(stem: str, json_rel: str, out_name: str) -> tuple[str, str, str]:
    src = DBC_DECODED / json_rel
    if not src.is_file():
        return "SKIP", f"missing decoded record JSON: {src}", ""
    out_dir = DBC_ENCODED / out_name
    proc = run_item_python("modding_encode_dbc.py", [str(src), "--output-dir", str(out_dir)], timeout=180)
    if proc.returncode != 0:
        return "FAIL", f"encoder exit {proc.returncode}", (proc.stderr or proc.stdout)[-1500:]
    index = _read_json(out_dir / "index.json")
    if len(index) != 1 or not index[0].get("payload_byte_exact_to_source"):
        row = index[0] if index else {}
        return "FAIL", f"{stem} payload byte-exact failed", json.dumps(row.get("error", row), ensure_ascii=False)[:1500]
    extra = ""
    if index[0].get("whole_file_byte_exact_to_source"):
        extra = "; whole-file byte-exact too"
    return "PASS", f"{stem} payload byte-exact ({index[0].get('payload_size')} bytes){extra}", ""


def check_dbc_official_stadium() -> tuple[str, str, str]:
    return _check_official("Stadium improvements", "Stadium improvements.json", "regression_stadium")


def check_dbc_official_japan() -> tuple[str, str, str]:
    return _check_official("japan wages 1", str(Path("game_cbd_corpus") / "japan wages 1.json"), "regression_japan")


def check_afe_repacked() -> tuple[str, str, str]:
    """AFE writer round trip: repack the decrypted 世界0.26.2 members byte-exactly."""
    input_dir = FMF_DIR / "decrypted" / "世界0.26.2" / "世界0.26.2"
    source_index = FMF_DIR / "index.json"
    if not input_dir.is_dir():
        return "SKIP", f"missing decrypted member tree: {input_dir}", ""
    if not source_index.is_file():
        return "SKIP", f"missing source index for time fields: {source_index}", ""
    out_path = FMF_DIR / "repacked" / "regression" / "世界0.26.2-repacked.fmf"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    proc = run_item_python("modding_editor_fmf_write.py", [
        "--input-dir", str(input_dir), "--output", str(out_path),
        "--root-name", "世界0.26.2", "--source-archive-stem", "世界0.26.2"], timeout=180)
    if proc.returncode != 0:
        return "FAIL", f"writer exit {proc.returncode}", (proc.stderr or proc.stdout)[-1500:]
    manifest = _read_json(Path(str(out_path) + ".verification.json"))
    ver = manifest.get("verification", {})
    if not (ver.get("member_paths_equal") and ver.get("byte_exact_member_content")
            and ver.get("byte_differences") == 0 and ver.get("reader_entry_count") == 3):
        return "FAIL", "verification manifest did not confirm 3/3 byte-exact members", json.dumps(ver, ensure_ascii=False)[:1500]
    return "PASS", f"repacked {manifest.get('archive_size')} bytes; 3/3 members byte-exact via local reader", ""


def check_save_toc() -> tuple[str, str, str]:
    """All workspace save samples: --toc full-member decompression validation."""
    ok, reason = game_dir_reachable()
    if not ok:
        # modding_read_save itself only needs the sample file; keep game-dir note informational.
        pass
    samples = sorted(SAVE_SAMPLES_DIR.glob("*.fm"))
    if not samples:
        return "SKIP", f"no save samples in {SAVE_SAMPLES_DIR}", ""
    per_sample = []
    errors = []
    for sample in samples:
        proc = run_item_python("modding_read_save.py", ["--toc", str(sample)], timeout=240)
        stem = sample.stem
        if proc.returncode != 0:
            errors.append(f"{stem}: exit {proc.returncode}: {(proc.stderr or proc.stdout)[-300:]}")
            per_sample.append({"sample": stem, "status": "FAIL"})
            continue
        toc_path = ROOT / "reports" / "save_decode" / "toc" / f"{stem}.toc.json"
        try:
            toc = _read_json(toc_path)
            validation = toc["full_member_validation"]
            n_toc, n_dec = toc["toc_entry_count"], validation["decompressed_member_count"]
            if n_toc != n_dec or n_toc <= 0:
                errors.append(f"{stem}: decompressed {n_dec} != toc {n_toc}")
                per_sample.append({"sample": stem, "status": "FAIL", "toc": n_toc, "decompressed": n_dec})
                continue
            per_sample.append({"sample": stem, "status": "PASS", "members": n_toc,
                               "checksum_frames": validation["frame_checksum_count"]})
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{stem}: {type(exc).__name__}: {exc}")
            per_sample.append({"sample": stem, "status": "FAIL", "error": str(exc)[:200]})
    detail = "; ".join(f"{row['sample']}={row.get('members', row['status'])}" for row in per_sample)
    if errors:
        return "FAIL", f"save TOC validation failed: {errors[0][:300]}", json.dumps(per_sample, ensure_ascii=False)[:2000]
    total = sum(row["members"] for row in per_sample)
    return "PASS", f"{len(samples)} samples, {total} members all decompressed+checksummed ({detail})", ""


def check_lang_layer_probe() -> tuple[str, str, str]:
    ok, reason = game_dir_reachable()
    if not ok:
        return "SKIP", f"game directory unreachable: {reason}", ""
    proc = run_item_python("lang_layer_probe.py", [], timeout=180)
    if proc.returncode != 0:
        return "FAIL", f"probe exit {proc.returncode}", (proc.stderr or proc.stdout)[-1500:]
    import re
    m = re.search(r"grammar walk: (\d+)/(\d+) files exact", proc.stdout)
    if not m:
        return "FAIL", "no 'grammar walk' summary in probe output", proc.stdout[-800:]
    ok_n, total_n = int(m.group(1)), int(m.group(2))
    if ok_n != total_n or total_n == 0:
        return "FAIL", f"grammar walk {ok_n}/{total_n} files exact", proc.stdout[-800:]
    miss = "misses: none" in proc.stdout
    return "PASS", f"grammar walk {ok_n}/{total_n} files exact; client table_8 order check {'none missing' if miss else 'with misses (see log)'}", ""


def check_lang_lookup_676() -> tuple[str, str, str]:
    ok, reason = game_dir_reachable()
    if not ok:
        return "SKIP", f"game directory unreachable: {reason}", ""
    proc = run_item_python("modding_db_names.py", ["--lookup", "676"], timeout=180)
    if proc.returncode != 0:
        return "FAIL", f"lookup exit {proc.returncode}", (proc.stderr or proc.stdout)[-1500:]
    try:
        result = json.loads(proc.stdout)
    except json.JSONDecodeError:
        start = proc.stdout.find("{")
        result = json.loads(proc.stdout[start:]) if start >= 0 else {}
    if not result.get("found"):
        return "FAIL", "lookup 676 not found", proc.stdout[-800:]
    names = [row.get("name", "") for row in result.get("results", [])]
    if not any("安菲尔德" in (name or "") for name in names):
        return "FAIL", f"lookup 676 did not return 安菲尔德 (got: {names})", proc.stdout[-800:]
    return "PASS", f"DBID 676 -> {' / '.join(filter(None, names))}", ""


def check_ltf_verify_sample() -> tuple[str, str, str]:
    sample = ROOT / "reports" / "editor_schema" / "ltf_sample_zhcn.ltf"
    if not sample.is_file():
        return "SKIP", f"missing .ltf sample: {sample} (recreate with modding_ltf.py --make-sample)", ""
    proc = run_item_python("modding_ltf.py", ["--verify-sample", str(sample)], timeout=120)
    if proc.returncode != 0:
        return "FAIL", f"verify-sample exit {proc.returncode}", (proc.stderr or proc.stdout)[-1500:]
    result = json.loads(proc.stdout)
    rows = result.get("rows", [])
    ok_rows = sum(1 for row in rows if row.get("ok"))
    if not result.get("roundtrip_ok") or ok_rows != len(rows) or ok_rows != 5:
        return "FAIL", f"roundtrip {ok_rows}/{len(rows)} rows", proc.stdout[-800:]
    return "PASS", "roundtrip_ok=true, 5/5 rows", ""


def check_schema_counts() -> tuple[str, str, str]:
    """schema re-run: XML extraction + exe-recovered enum merge -> 3009 fields / 304 enums."""
    pack = ROOT / "resources_modding" / "comp editor" / "comp editor" / "format"
    if not pack.is_dir():
        return "SKIP", f"missing extracted resource pack: {pack}", ""
    proc = run_item_python("modding_editor_schema.py", [], timeout=300)
    if proc.returncode != 0:
        return "FAIL", f"schema extractor exit {proc.returncode}", (proc.stderr or proc.stdout)[-1500:]
    master_path = ROOT / "reports" / "editor_schema" / "master.json"
    meta = _read_json(master_path)["meta"]
    xml_enums = meta.get("enum_tables")
    # documented chain (EXE_ENUMS.md): the 304-enum baseline includes the 15
    # exe-recovered tables merged from enum_extras.json via merge_enum_extras.py
    extras = ROOT / "reports" / "editor_schema" / "enum_extras.json"
    if not extras.is_file():
        return "SKIP", f"missing {extras}; XML-only run yielded {xml_enums} enums (fields={meta.get('distinct_field_codes')})", ""
    proc = run_item_python("build_enum_extras.py", [], timeout=180)
    if proc.returncode != 0:
        return "FAIL", f"build_enum_extras exit {proc.returncode}", (proc.stderr or proc.stdout)[-1500:]
    proc = run_item_python("merge_enum_extras.py", [], timeout=120)
    if proc.returncode != 0:
        return "FAIL", f"merge_enum_extras exit {proc.returncode}", (proc.stderr or proc.stdout)[-1500:]
    meta = _read_json(master_path)["meta"]
    fields, enums = meta.get("distinct_field_codes"), meta.get("enum_tables")
    unresolved = meta.get("enum_refs_unresolved", [])
    problems = []
    if fields != 3009:
        problems.append(f"distinct_field_codes={fields} != 3009")
    if enums != 304:
        problems.append(f"enum_tables={enums} != 304 (xml-only was {xml_enums})")
    if unresolved:
        problems.append(f"enum_refs_unresolved={unresolved} != [] (crrp stays as empty exe-recovered table)")
    if problems:
        return "FAIL", "; ".join(problems), ""
    return "PASS", (f"distinct_field_codes={fields}, enum_tables={enums} "
                    f"(xml {xml_enums} + 15 exe-recovered; unresolved={unresolved}), "
                    f"entities={meta.get('entities')}, parse_errors={len(meta.get('parse_errors', []))}"), ""


def check_census_counts() -> tuple[str, str, str]:
    ok, reason = game_dir_reachable()
    if not ok:
        return "SKIP", f"game data root unreachable: {reason}", ""
    proc = run_item_python("modding_census_containers.py", [], timeout=540)
    if proc.returncode != 0:
        return "FAIL", f"census exit {proc.returncode}", (proc.stderr or proc.stdout)[-1500:]
    census = _read_json(QA_DIR / "CONTAINER_CENSUS.json")
    save = census.get("save_census", {})
    problems = []
    if census.get("data_file_count") != 3861:
        problems.append(f"data_file_count={census.get('data_file_count')} != 3861")
    if save.get("directory_member_count") != 1092 or save.get("fully_decompressed_member_count") != 1092:
        problems.append(f"save members={save.get('directory_member_count')}/"
                        f"{save.get('fully_decompressed_member_count')} != 1092/1092")
    magic = census.get("magic_category_counts", {})
    for key, expected in (("afe.", 2), ("fmf.", 34), ("cbd.", 35), ("tad.", 44)):
        if magic.get(key) != expected:
            problems.append(f"magic[{key}]={magic.get(key)} != {expected}")
    if problems:
        return "FAIL", "; ".join(problems), ""
    return "PASS", (f"{census['data_file_count']} data files; magic afe.=2/fmf.=34/cbd.=35/tad.=44; "
                    f"{save.get('directory_member_count')} save members all decompressed"), ""


def check_census_selftest() -> tuple[str, str, str]:
    ok, reason = game_dir_reachable()
    if not ok:
        return "SKIP", f"game data root unreachable (official FMF needed): {reason}", ""
    proc = run_item_python("modding_census_selftest.py", [], timeout=420)
    if proc.returncode != 0:
        return "FAIL", f"selftest exit {proc.returncode}", (proc.stderr or proc.stdout)[-1500:]
    evidence = _read_json(QA_DIR / "SELFTEST_ROUNDTRIP.json")
    status = evidence.get("status")
    if status not in ("ok", "official_shape_compat_gap"):
        return "FAIL", f"selftest status={status}", json.dumps(evidence, ensure_ascii=False)[:1200]
    return "PASS", f"selftest status={status}", ""


def check_preflight_xml() -> tuple[str, str, str]:
    """Editor-XML entry point for editor_preflight.py: self-test + fixture matrix.

    Uses only the fixtures committed under reports/qa/fixtures/preflight_xml, so
    this item never depends on the user's Documents folder or on tmp_* scratch.
    """
    fixture_dir = QA_DIR / "fixtures" / "preflight_xml"
    matrix_path = fixture_dir / "EXPECTED_MATRIX.json"
    if not matrix_path.is_file():
        return "SKIP", f"fixture matrix missing: {matrix_path.relative_to(ROOT)}", ""
    matrix = _read_json(matrix_path)
    expected_files = {entry["file"] for entry in matrix.get("fixtures", [])}
    missing = sorted(name for name in expected_files if not (fixture_dir / name).is_file())
    if missing:
        return "SKIP", f"fixture files missing: {missing[:3]}", ""

    sync = run_item_python("make_preflight_xml_fixtures.py", ["--check"], timeout=120)
    if sync.returncode != 0:
        return "FAIL", "committed fixtures differ from the generator", (sync.stderr or sync.stdout)[-1500:]

    proc = run_item_python("editor_preflight.py", ["--self-test"], timeout=300)
    if proc.returncode != 0:
        return "FAIL", f"--self-test exit {proc.returncode}", (proc.stderr or proc.stdout)[-1500:]
    try:
        selftest = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return "FAIL", "--self-test output is not JSON", proc.stdout[-1500:]
    if selftest.get("status") != "PASS":
        failing = [c["case"] for c in selftest.get("cases", []) if not c.get("pass")]
        return "FAIL", f"self-test {selftest.get('passed')}/{selftest.get('total')} failed: {failing[:3]}", ""

    xml_cases = [c for c in selftest.get("cases", []) if str(c.get("case", "")).startswith("xml:")]
    if len(xml_cases) != len(expected_files):
        return "FAIL", f"xml self-test cases {len(xml_cases)} != fixtures {len(expected_files)}", ""

    # End-to-end CLI on the clean fixture: exit 0, reference index consumed, and
    # the forced route (--xml) and extension route must agree.
    clean = fixture_dir / "clean_archive.xml"
    auto = run_item_python("editor_preflight.py", [str(clean), "--quiet"], timeout=180)
    forced = run_item_python("editor_preflight.py", [str(clean), "--xml", "--quiet"], timeout=180)
    if auto.returncode != 0 or forced.returncode != 0:
        return "FAIL", f"clean fixture exit auto={auto.returncode} forced={forced.returncode}", \
            (auto.stderr or forced.stderr)[-1500:]
    auto_json, forced_json = json.loads(auto.stdout), json.loads(forced.stdout)
    auto_input, forced_input = auto_json["inputs"][0], forced_json["inputs"][0]
    if auto_input.get("input_route") != "editor_xml" or forced_input.get("input_route") != "editor_xml":
        return "FAIL", ("route not detected as editor_xml: "
                        f"auto={auto_input.get('input_route')} forced={forced_input.get('input_route')}"), ""
    if (auto_input["summary"]["violations"] != forced_input["summary"]["violations"]
            or auto_input["decoded_record_count"] != forced_input["decoded_record_count"]):
        return "FAIL", "auto and forced XML routes disagree on the clean fixture", ""

    # Mixed-input support: one XML fixture + one decoded JSON archive in one run.
    mixed_target = next((DBC_DECODED / f"{stem}.json" for stem in USER_DBC_STEMS
                         if (DBC_DECODED / f"{stem}.json").is_file()), None)
    routes = "xml-only"
    if mixed_target is not None:
        mixed = run_item_python("editor_preflight.py",
                               [str(clean), str(mixed_target), "--quiet"], timeout=300)
        if mixed.returncode not in (0, 1):
            return "FAIL", f"mixed input run exit {mixed.returncode}", (mixed.stderr or mixed.stdout)[-1500:]
        mixed_json = json.loads(mixed.stdout)
        seen = [row.get("input_route") for row in mixed_json["inputs"]]
        if seen != ["editor_xml", "dbc_decoded"]:
            return "FAIL", f"mixed input routes {seen} != ['editor_xml','dbc_decoded']", ""
        routes = "xml+dbc mixed"

    # The --cross-check self-consistency guard must keep its stronger conditions.
    # Verdict equality alone survives a projection that drops rows (empty==empty),
    # so the regression asserts the candidate-count and row-count clauses too; if
    # someone weakens the guard back to verdict-only, this item fails.
    cross = run_item_python("editor_preflight.py", [str(clean), "--cross-check", "--quiet"],
                            timeout=300)
    if cross.returncode != 0:
        return "FAIL", f"cross-check exit {cross.returncode}", (cross.stderr or cross.stdout)[-1500:]
    cross_cc = json.loads(cross.stdout)["inputs"][0].get("cross_check") or {}
    for flag in ("verdicts_equal", "evaluated_equal", "record_count_equal", "passes"):
        if cross_cc.get(flag) is not True:
            return ("FAIL",
                    f"cross-check guard degraded: {flag}={cross_cc.get(flag)!r} "
                    f"(expected True; verdict-only equality is not sufficient)",
                    json.dumps(cross_cc, ensure_ascii=False)[:1200])

    # And the clean fixture must keep executing every rule as a positive case.
    clean_case = next((c for c in selftest.get("cases", [])
                       if c.get("case") == "xml:clean_archive.xml"), None)
    if clean_case is None:
        return "FAIL", "clean fixture case missing from --self-test", ""
    if clean_case.get("unevaluated_rules"):
        return "FAIL", ("clean fixture no longer exercises these rules as positives: "
                        f"{clean_case['unevaluated_rules']}"), ""
    if clean_case.get("skipped"):
        return "FAIL", ("clean fixture has skipped/gated checks, so its positives are not "
                        f"real judgements: {clean_case['skipped']}"), ""

    # The guards are only trustworthy if they demonstrably reject bad input, so
    # the negative controls must be present and green.
    guard_cases = [c for c in selftest.get("cases", [])
                   if str(c.get("case", "")).startswith("guard:")]
    if len(guard_cases) < 3:
        return "FAIL", (f"expected >=3 guard negative controls, found {len(guard_cases)}: "
                        "the equality guards would be unverified"), ""
    bad_guards = [c["case"] for c in guard_cases if not c.get("pass")]
    if bad_guards:
        return (("FAIL",
                 f"guard negative controls failing (guard no longer rejects bad input): {bad_guards}",
                 json.dumps([c for c in guard_cases if not c.get("pass")],
                            ensure_ascii=False)[:1200]))

    # Diagnostics must stay actionable. Each of these failure modes used to
    # report only "not well-formed", which tells a user nothing about what to
    # change. Assert the hint text, so removing it fails the run.
    bad_inputs = {
        "gbk_encoded.xml": None,      # written below as GBK bytes
        "json_saved_as_xml.xml": b'{"tool": "someone pasted a decode export"}',
    }
    edge_dir = ROOT / "tmp_b44" / "edge_regression"
    edge_dir.mkdir(parents=True, exist_ok=True)
    gbk_path = edge_dir / "gbk_encoded.xml"
    base_text = clean.read_text(encoding="utf-8")
    # Insert a non-ASCII comment rather than rewriting a value: the fixture is
    # regenerated by make_preflight_xml_fixtures.py, so piggybacking on a
    # specific attribute value would break the moment that value changes.
    gbk_text = base_text.replace("<record>", "<record><!-- 中文 -->", 1)
    if gbk_text == base_text:
        return "FAIL", "could not inject a non-ASCII marker into the clean fixture", ""
    gbk_path.write_bytes(gbk_text.encode("gbk"))
    fake_xml = edge_dir / "json_saved_as_xml.xml"
    fake_xml.write_bytes(bad_inputs["json_saved_as_xml.xml"])
    try:
        gbk_run = run_item_python("editor_preflight.py", [str(gbk_path), "--quiet"], timeout=300)
        if gbk_run.returncode != 2:
            return "FAIL", f"GBK input should exit 2, got {gbk_run.returncode}", ""
        gbk_msg = (gbk_run.stderr or "") + (gbk_run.stdout or "")
        if "not valid UTF-8" not in gbk_msg:
            return ("FAIL", "GBK input is rejected without an encoding hint, so the user "
                            "cannot tell what to fix", gbk_msg[-800:])
        fake_run = run_item_python("editor_preflight.py", [str(fake_xml), "--quiet"], timeout=300)
        if fake_run.returncode != 2:
            return "FAIL", f"JSON-as-.xml should exit 2, got {fake_run.returncode}", ""
        fake_msg = (fake_run.stderr or "") + (fake_run.stdout or "")
        if "looks like JSON" not in fake_msg:
            return ("FAIL", "JSON saved as .xml is rejected without saying it looks like JSON",
                    fake_msg[-800:])
        # --xml misuse is only diagnosable when the input is *not* an .xml file:
        # forcing the XML route onto a decoded JSON export. Using the fake .xml
        # here would test nothing, because the suffix already selects that route.
        json_path = edge_dir / "decoded_export.json"
        json_path.write_text('{"tool": "decoded export", "db_changes_table": {}}',
                             encoding="utf-8")
        try:
            forced = run_item_python("editor_preflight.py",
                                    [str(json_path), str(clean), "--xml", "--quiet"], timeout=300)
            if forced.returncode != 2:
                return ("FAIL", f"--xml on a .json input should exit 2, got {forced.returncode}",
                        (forced.stderr or "")[-800:])
            if "--xml forces" not in (forced.stderr or ""):
                return ("FAIL", "--xml misuse does not name the flag in its diagnostic",
                        (forced.stderr or "")[-800:])
        finally:
            json_path.unlink(missing_ok=True)
    finally:
        for leftover in (gbk_path, fake_xml):
            leftover.unlink(missing_ok=True)
        try:
            edge_dir.rmdir()
        except OSError:
            pass

    # Task book route (a) asks for the inline route to agree with the explicit
    # CLI chain. Use one committed-fixture-sized archive so this stays fast; the
    # full four-archive run stays available via preflight_xml_cli_chain.py.
    chain = run_item_python("preflight_xml_cli_chain.py", [], timeout=1500)
    if chain.returncode != 0:
        return ("FAIL", f"inline vs CLI chain comparison failed (exit {chain.returncode})",
                (chain.stderr or chain.stdout)[-1500:])
    chain_report = json.loads((ROOT / "reports" / "editor_gen" / "preflight_xml"
                               / "cli_chain_equivalence.json").read_text(encoding="utf-8"))
    if chain_report["archives_comparable"] < 1:
        return "FAIL", "no archive could be compared against the CLI chain", ""
    if not chain_report["all_comparable_agree"]:
        bad = [row["archive"] for row in chain_report["rows"]
               if row["comparable"] and not (row["verdicts_equal"] and row["evaluated_equal"])]
        return "FAIL", f"inline and CLI chain disagree on: {bad}", ""
    # A refused archive must stay refused-and-explained rather than becoming a
    # silent pass: the divergence is documented, so its absence should be loud.
    for row in chain_report["rows"]:
        if not row["comparable"] and not row.get("cli_error"):
            return ("FAIL", f"{row['archive']}: CLI refused without a recorded reason", "")

    # DANGLING-REFERENCE must actually judge references on real archives. It used
    # to report nothing even with an index supplied, because _change() only read
    # nwlv.valu while record-valued FK edits keep the value under the target
    # field's own code. Guard both halves: it must judge, and it must be able to
    # fire (the script removes one indexed ID and requires findings).
    refs = run_item_python("preflight_xml_reference_index.py", [], timeout=1800)
    if refs.returncode != 0:
        return ("FAIL",
                f"reference-index check failed (exit {refs.returncode})",
                (refs.stderr or refs.stdout)[-1500:])
    ref_report = json.loads((ROOT / "reports" / "editor_gen" / "preflight_xml"
                             / "reference_index_runs.json").read_text(encoding="utf-8"))
    judged = [row for row in ref_report["rows"] if row.get("reference_candidates")]
    if not judged:
        return "FAIL", "no archive judged a single foreign-key reference", ""
    silent = [row["archive"] for row in judged
              if not row["negative_control"]["rows_flagged"]]
    if silent:
        return ("FAIL",
                f"DANGLING-REFERENCE cannot fire on {silent}: removing an indexed ID "
                f"flagged nothing, so the rule is still effectively dead", "")

    # The report quotes ~112 concrete numbers in hand-written tables; they can
    # drift from the JSON without anything failing. Re-derive them.
    doccheck = run_item_python("check_preflight_doc_numbers.py", [], timeout=300)
    if doccheck.returncode != 0:
        return ("FAIL",
                f"report numbers disagree with machine-readable evidence "
                f"(exit {doccheck.returncode})",
                (doccheck.stderr or doccheck.stdout)[-1500:])
    doc_line = next((line for line in (doccheck.stdout or "").splitlines()
                     if line.startswith("checked ")), "numbers checked")

    return "PASS", (f"{len(expected_files)} XML fixtures / {selftest.get('passed')} self-test cases "
                     f"PASS ({len([k for k in clean_case.get('evaluated', {})])} rules exercised "
                     f"as positives), {routes}, route detection auto==forced, "
                     f"{len(guard_cases)} guard negative controls green, "
                     f"doc numbers verified ({doc_line.split()[1]}), "
                     f"input diagnostics actionable, inline==CLI chain on "
                     f"{chain_report['archives_comparable']} archive(s), "
                     f"dangling-reference live on {len(judged)} archive(s)"), ""


# ------------------------------------------------------------------ registry

ITEMS = [
    ("dbc_user_payload", "DBC 12 用户档案 payload byte-exact（canonical）", check_dbc_user_payload),
    ("dbc_user_wholefile", "DBC 12 用户档案 整文件 byte-exact（--reuse-source-frame）", check_dbc_user_wholefile),
    ("dbc_official_stadium", "官方 Stadium improvements payload byte-exact", check_dbc_official_stadium),
    ("dbc_official_japan", "官方 japan wages 1.dbc payload byte-exact", check_dbc_official_japan),
    ("afe_repacked", "AFE repacked 逐字节复刻（世界0.26.2 三成员）", check_afe_repacked),
    ("save_toc", "save 4 样本 --toc 全成员解压校验", check_save_toc),
    ("lang_layer_probe", "语言层 lang_layer_probe.py 全表游走", check_lang_layer_probe),
    ("lang_lookup_676", "语言层 --lookup 676 → 安菲尔德", check_lang_lookup_676),
    ("ltf_verify_sample", "ltf --verify-sample 回环 5/5", check_ltf_verify_sample),
    ("schema_counts", "schema 重跑计数 3009 字段 / 304 枚举", check_schema_counts),
    ("census_counts", "普查计数 3,861 文件 / 1,092 成员", check_census_counts),
    ("census_selftest", "官方写链回环自检（SELFTEST_ROUNDTRIP）", check_census_selftest),
    ("preflight_xml", "preflight XML 直入口（fixtures 矩阵 + 自检 + 混合输入）", check_preflight_xml),
]


# --------------------------------------------------------------------- runner

def run_suite(only: list[str] | None) -> int:
    started = time.time()
    results = []
    for item_id, title, check in ITEMS:
        if only and item_id not in only:
            continue
        t0 = time.time()
        try:
            status, detail, error = check()
        except subprocess.TimeoutExpired:
            status, detail, error = "FAIL", f"timeout after {int(time.time()-t0)}s", "subprocess timeout"
        except Exception as exc:  # noqa: BLE001
            status, detail, error = "FAIL", f"runner error: {type(exc).__name__}: {exc}", ""
        seconds = time.time() - t0
        results.append({
            "id": item_id,
            "title": title,
            "status": status,
            "seconds": round(seconds, 2),
            "detail": detail,
            "error": error,
            "rerun": _cmdline("run_regression.py", [f"--only {item_id}"]),
        })
        marker = {"PASS": "PASS", "FAIL": "FAIL", "SKIP": "SKIP"}.get(status, status)
        print(f"[{marker}] {item_id}: {detail} ({seconds:.1f}s)", flush=True)
        if error:
            print(f"       error tail: {error[-400:]}", flush=True)

    counts = {key: sum(1 for r in results if r["status"] == key)
              for key in ("PASS", "FAIL", "SKIP")}
    total_seconds = time.time() - started
    baseline = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "workspace": str(ROOT),
        "python": sys.version.split()[0],
        "game_dir_reachable": game_dir_reachable()[0],
        "total_seconds": round(total_seconds, 1),
        "summary": {"pass": counts["PASS"], "fail": counts["FAIL"],
                    "skip": counts["SKIP"], "total": len(results)},
        "items": results,
    }
    if not only:  # full runs overwrite the baseline; partial runs do not
        QA_DIR.mkdir(parents=True, exist_ok=True)
        BASELINE_PATH.write_text(json.dumps(baseline, ensure_ascii=False, indent=2) + "\n",
                                 encoding="utf-8")

    # terminal summary table
    width = max(len(r["title"]) for r in results) if results else 10
    print()
    print(f"{'回归项':<{width}}  状态  耗时   说明")
    print("-" * (width + 60))
    for r in results:
        print(f"{r['title']:<{width}}  {r['status']:^4}  {r['seconds']:>5.1f}s  {r['detail']}")
    print("-" * (width + 60))
    print(f"合计 {len(results)} 项：PASS {counts['PASS']} / FAIL {counts['FAIL']} / SKIP {counts['SKIP']}"
          f"  ({total_seconds:.1f}s)")
    if not only:
        print(f"基线：{BASELINE_PATH}")

    failed = [r for r in results if r["status"] == "FAIL"]
    if failed:
        first = failed[0]
        print()
        print(f"首因：{first['id']} — {first['detail']}")
        if first.get("error"):
            print(first["error"][-800:])
        print(f"重跑命令：{first['rerun']}")
        return 1
    return 0


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="FM24 modding workspace one-click regression suite")
    parser.add_argument("--only", help="comma separated item ids to run (see --list)")
    parser.add_argument("--list", action="store_true", help="list item ids and exit")
    args = parser.parse_args()
    if args.list:
        for item_id, title, _ in ITEMS:
            print(f"{item_id}: {title}")
        return 0
    only = [part.strip() for part in args.only.split(",")] if args.only else None
    if only:
        known = {item_id for item_id, _, _ in ITEMS}
        unknown = [part for part in only if part not in known]
        if unknown:
            print(f"unknown item id(s): {unknown}; use --list", file=sys.stderr)
            return 2
    return run_suite(only)


if __name__ == "__main__":
    raise SystemExit(main())
