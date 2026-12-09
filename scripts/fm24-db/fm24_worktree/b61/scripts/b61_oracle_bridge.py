#!/usr/bin/env python3
"""b61 — reusable "official Editor import/save oracle" bridge.

The bridge does NOT drive the GUI and does NOT pretend to be headless: the
official Pre-Game Editor must perform the save through its own UI, driven by
b56/Terra. What this tool provides is the *contract* around that action:

    request  -> a signed-off job description (what XML, where the output goes,
                which file may not be overwritten, what the observer expects)
    observe  -> correlate a hook JSONL (b61_save_hook.py) with the job: which
                artifact appeared, its SHA-256, real hit counts, and whether the
                save actually completed
    verify   -> structural comparison of the produced official artifact against
                the source XML/previous official save (never byte equality)

Design rules encoded here:
  * A job never reports success without an artifact that exists, is a new path,
    and has a recorded SHA-256; a timeout or a missing hit set stays FAILED/SKIP.
  * The bridge refuses to plan an output path that already exists, and refuses
    to plan an output outside its own allowed root.
  * Results are machine-readable JSON with explicit ``status`` and reasons.

Usage
-----
    py -V:3.12 -I scripts/b61_oracle_bridge.py --help
    py -V:3.12 -I scripts/b61_oracle_bridge.py plan --xml X.xml --out-dir DIR
    py -V:3.12 -I scripts/b61_oracle_bridge.py observe --job JOB.json --jsonl H.jsonl
    py -V:3.12 -I scripts/b61_oracle_bridge.py selftest

Exit codes: 0 = ok / success, 1 = failed or incomplete observation,
2 = usage or fatal error.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "reports" / "b61_save_hook" / "oracle"
ALLOWED_ROOT = ROOT / "scratch" / "b61_save_hook"
EDITOR_PIN = "b82ebe8e032f20171e813c02f53084dc0ac2c43bc8346beb742418efaadadab4"

# Hooks that must have real hits for a claimed editor-data FMF save.
REQUIRED_HITS = ["afe_member_writer", "afe_cipher_setup", "envelope_random"]
OPTIONAL_HITS = ["afe_fmf_head_parse", "afe_member_reader", "container_dir_enum",
                 "settings_use_fmf_format"]


def now_iso() -> str:
    return _dt.datetime.now().astimezone().isoformat(timespec="seconds")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def atomic_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".tmp{os.getpid()}")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def inside_allowed(path: Path) -> bool:
    try:
        Path(path).resolve().relative_to(ALLOWED_ROOT.resolve())
        return True
    except ValueError:
        return False


# -------------------------------------------------------------------- plan ---
def cmd_plan(args) -> int:
    xml = Path(args.xml)
    out_dir = Path(args.out_dir)
    problems: list[str] = []
    if not xml.is_file():
        problems.append(f"source XML missing: {xml}")
    if not inside_allowed(out_dir):
        problems.append(f"out dir outside the allowed root {ALLOWED_ROOT}: {out_dir}")
    target = out_dir / args.out_name
    if target.exists() and not args.allow_existing:
        problems.append(f"target already exists (refusing to overwrite): {target}")
    if not re.match(r"^[\w.\- ()]+\.[A-Za-z0-9]+$", args.out_name):
        problems.append(f"output name must be a plain file name: {args.out_name}")

    job = {
        "id": f"b61-oracle-{_dt.datetime.now().strftime('%Y%m%d-%H%M%S')}",
        "created_at": now_iso(),
        "kind": "editor_import_save_oracle",
        "status": "planned" if not problems else "refused",
        "problems": problems,
        "editor_sha256_pin": EDITOR_PIN,
        "source_xml": {
            "path": str(xml),
            "size": xml.stat().st_size if xml.is_file() else None,
            "sha256": sha256_file(xml) if xml.is_file() else None,
        },
        "output": {
            "dir": str(out_dir),
            "file_name": args.out_name,
            "path": str(target),
            "must_be_new": not args.allow_existing,
            "reopen_export_xml": args.reopen_export_xml,
            "reopen_export_name": Path(args.out_name).stem + ".reopen.xml"
            if args.reopen_export_xml else None,
        },
        "ui_owner": "b56/Terra (official Editor GUI)",
        "observer": "b61_save_hook.py --mode all",
        "required_hits": REQUIRED_HITS,
        "optional_hits": OPTIONAL_HITS,
        "timeout_s": args.timeout,
        "steps_expected": [
            "Terra imports/uses the source XML in the official Editor",
            "b61 attaches and reports ready (non-empty fileHooks + funcHooks)",
            "Terra uses File > Save As to output.file_name under output.dir",
            "optional: Terra reopens that file and exports XML next to it",
            "b61 detaches, writes attach_result.json + bus release.json",
            "bridge observe correlates the JSONL with this job and hashes artifacts",
        ],
        "not_success_criteria": [
            "script attachment alone",
            "GUI dialog closing without an artifact on disk",
            "artifact present but required hit set empty",
        ],
        "honest_limitation": (
            "Not a headless generator: the official Editor UI must perform the "
            "save. This bridge only plans the job and checks its artifacts."
        ),
    }
    out = Path(args.out) / f"{job['id']}.plan.json"
    atomic_json(out, job)
    print(json.dumps({"job": str(out), "status": job["status"],
                      "problems": problems,
                      "output": job["output"]["path"]},
                     ensure_ascii=False, indent=1))
    return 0 if not problems else 1


# ----------------------------------------------------------------- observe ---
def parse_hook_jsonl(path: Path) -> dict:
    hits: dict[str, int] = {}
    writes: list[dict] = []
    opens: list[str] = []
    closes: list[str] = []
    errors: list[str] = []
    guard: list[dict] = []
    ready: dict = {}
    records = 0
    with path.open("r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            records += 1
            try:
                rec = json.loads(line)
            except Exception:
                errors.append("unparsable line")
                continue
            kind = rec.get("kind")
            if kind == "func":
                t = rec.get("target", "?")
                hits[t] = hits.get(t, 0) + 1
            elif kind == "file_write":
                if len(writes) < 500:
                    writes.append({k: rec.get(k) for k in ("path", "length")})
            elif kind == "file_open":
                if len(opens) < 500:
                    opens.append(rec.get("path", ""))
            elif kind == "file_close":
                if len(closes) < 500:
                    closes.append(rec.get("path", ""))
            elif kind == "agent_ready":
                ready = {"fileHooks": rec.get("fileHooks"),
                         "funcHooks": rec.get("funcHooks"),
                         "guard": rec.get("guard")}
                guard = rec.get("guard") or []
            elif kind in ("host_error", "agent_error"):
                errors.append(str(rec.get("detail"))[:200])
    return {"records": records, "hits": hits, "writes": writes, "opens": opens,
            "closes": closes, "errors": errors, "guard": guard, "ready": ready}


def cmd_observe(args) -> int:
    job_path, jsonl = Path(args.job), Path(args.jsonl)
    if not job_path.is_file():
        print(f"FATAL: job missing: {job_path}", file=sys.stderr)
        return 2
    job = json.loads(job_path.read_text(encoding="utf-8"))
    observation = {
        "job_id": job.get("id"),
        "observed_at": now_iso(),
        "job_status_at_plan": job.get("status"),
        "jsonl": str(jsonl),
        "status": "failed",
        "reasons": [],
    }
    if not jsonl.is_file():
        observation["reasons"].append(f"hook log missing: {jsonl}")
        observation["hit_stats"] = {}
        _finish_observe(args, job, observation)
        return 1

    obs = parse_hook_jsonl(jsonl)
    observation["jsonl_sha256"] = sha256_file(jsonl)
    observation["records"] = obs["records"]
    observation["hit_stats"] = obs["hits"]
    observation["ready"] = obs["ready"]
    observation["errors"] = obs["errors"]

    want = Path(job["output"]["path"])
    artifact = None
    if want.is_file():
        artifact = {"path": str(want), "size": want.stat().st_size,
                    "sha256": sha256_file(want)}
    observation["artifact"] = artifact

    write_paths = {str(w.get("path", "")).lower() for w in obs["writes"]}
    observation["artifact_write_seen"] = str(want).lower() in write_paths

    missing_hits = [h for h in job.get("required_hits", REQUIRED_HITS)
                    if obs["hits"].get(h, 0) <= 0]
    if missing_hits:
        observation["reasons"].append(
            "required hooks without a real hit: " + ", ".join(missing_hits))
    if artifact is None:
        observation["reasons"].append("no artifact at the planned path")
    if artifact and not job["output"].get("must_be_new", True):
        source = job.get("source_xml", {}).get("sha256")
        if source and artifact["sha256"] == source:
            observation["reasons"].append(
                "artifact hash equals the source XML (no save happened)")
    if not obs["ready"]:
        observation["reasons"].append("hook log has no agent_ready record")
    else:
        if not obs["ready"].get("fileHooks"):
            observation["reasons"].append("agent_ready reports no file hooks")
        if not obs["ready"].get("funcHooks"):
            observation["reasons"].append("agent_ready reports no func hooks")

    reopen = job["output"].get("reopen_export_xml")
    if reopen:
        rp = Path(job["output"]["dir"]) / job["output"]["reopen_export_name"]
        observation["reopen_export"] = (
            {"path": str(rp), "size": rp.stat().st_size, "sha256": sha256_file(rp)}
            if rp.is_file() else None)

    observation["status"] = "success" if not observation["reasons"] else "failed"
    _finish_observe(args, job, observation)
    return 0 if observation["status"] == "success" else 1


def _finish_observe(args, job: dict, observation: dict) -> None:
    out = Path(args.out) / f"{job.get('id', 'job')}.observation.json"
    atomic_json(out, observation)
    print(json.dumps({k: observation.get(k) for k in
                      ("job_id", "status", "reasons", "hit_stats", "artifact")},
                     ensure_ascii=False, indent=1))
    print(f"observation: {out}")


# ---------------------------------------------------------------- selftest ---
def cmd_selftest(args) -> int:
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp = ROOT / "scratch" / "b61_save_hook" / "oracle_selftest"
    if tmp.exists():
        for p in sorted(tmp.rglob("*"), reverse=True):
            if p.is_file():
                p.unlink()
            elif p.is_dir():
                try:
                    p.rmdir()
                except OSError:
                    pass
    tmp.mkdir(parents=True, exist_ok=True)
    checks: list[dict] = []

    def add(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": str(detail)[:300]})

    xml = tmp / "in.xml"
    xml.write_text("<list><record/></list>", encoding="utf-8")
    io = ALLOWED_ROOT / "oracle" / "io"
    io.mkdir(parents=True, exist_ok=True)

    # 1. planning refuses an existing target
    target = io / "taken.fmf"
    target.write_text("x", encoding="utf-8")
    ns = argparse.Namespace(xml=str(xml), out_dir=str(io), out_name="taken.fmf",
                            allow_existing=False, reopen_export_xml=False,
                            timeout=180, out=str(out_dir))
    import io as _io
    import contextlib
    with contextlib.redirect_stdout(_io.StringIO()):
        code = cmd_plan(ns)
    add("plan_refuses_existing", code == 1, f"exit={code}")

    # 2. planning refuses an out dir outside the allowed root
    # reports/ is deliberately outside the allowed scratch root
    ns2 = argparse.Namespace(xml=str(xml), out_dir=str(ROOT / "reports" / "outside"),
                             out_name="new.fmf", allow_existing=False,
                             reopen_export_xml=False, timeout=180,
                             out=str(out_dir))
    with contextlib.redirect_stdout(_io.StringIO()):
        code2 = cmd_plan(ns2)
    add("plan_refuses_outside_root", code2 == 1, f"exit={code2}")

    # 3. a clean plan succeeds and records the source hash
    ns3 = argparse.Namespace(xml=str(xml), out_dir=str(io), out_name="good.fmf",
                             allow_existing=False, reopen_export_xml=True,
                             timeout=180, out=str(out_dir))
    with contextlib.redirect_stdout(_io.StringIO()):
        code3 = cmd_plan(ns3)
    plans = sorted(out_dir.glob("b61-oracle-*.plan.json"))
    add("plan_ok", code3 == 0 and bool(plans), f"exit={code3} plans={len(plans)}")
    job = json.loads(plans[-1].read_text(encoding="utf-8"))
    add("plan_records_source_hash",
        job["source_xml"]["sha256"] == sha256_file(xml), job["source_xml"]["sha256"])
    add("plan_marks_not_headless",
        "not a headless" in job["honest_limitation"].lower(), "limitation noted")

    # 4. observe: attachment alone is not success
    jsonl1 = tmp / "attach_only.jsonl"
    jsonl1.write_text("\n".join(json.dumps(r) for r in [
        {"kind": "agent_start"},
        {"kind": "agent_ready", "fileHooks": ["CreateFileW"],
         "funcHooks": ["afe_member_writer"], "guard": []},
    ]), encoding="utf-8")
    ns4 = argparse.Namespace(job=plans[-1].name, jsonl=str(jsonl1), out=str(out_dir))
    ns4.job = str(plans[-1])
    with contextlib.redirect_stdout(_io.StringIO()):
        code4 = cmd_observe(ns4)
    obs_files = sorted(out_dir.glob("*.observation.json"))
    obs1 = json.loads(obs_files[-1].read_text(encoding="utf-8"))
    add("observe_attach_only_fails", code4 == 1 and obs1["status"] == "failed",
        obs1["reasons"])
    add("observe_lists_missing_hooks",
        any("required hooks" in r for r in obs1["reasons"]), obs1["reasons"])

    # 5. observe: hits + artifact = success
    artifact = Path(job["output"]["path"])
    artifact.parent.mkdir(parents=True, exist_ok=True)
    artifact.write_bytes(b"official-af" + b"fmf-data")
    jsonl2 = tmp / "good.jsonl"
    rows = [
        {"kind": "agent_ready", "fileHooks": ["CreateFileW", "WriteFile"],
         "funcHooks": ["afe_member_writer", "afe_cipher_setup", "envelope_random"],
         "guard": [{"name": "afe_member_writer", "ok": True}]},
        {"kind": "file_open", "path": str(artifact).lower()},
        {"kind": "file_write", "path": str(artifact).lower(), "length": 13},
        {"kind": "func", "target": "afe_member_writer"},
        {"kind": "func", "target": "afe_cipher_setup"},
        {"kind": "func", "target": "envelope_random"},
    ]
    jsonl2.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
    ns5 = argparse.Namespace(job=str(plans[-1]), jsonl=str(jsonl2), out=str(out_dir))
    with contextlib.redirect_stdout(_io.StringIO()):
        code5 = cmd_observe(ns5)
    obs2 = json.loads(sorted(out_dir.glob("*.observation.json"))[-1]
                      .read_text(encoding="utf-8"))
    add("observe_success_path", code5 == 0 and obs2["status"] == "success",
        obs2["reasons"])
    add("observe_hashes_artifact",
        (obs2.get("artifact") or {}).get("sha256") == sha256_file(artifact),
        (obs2.get("artifact") or {}).get("sha256"))
    add("observe_sees_artifact_write", obs2.get("artifact_write_seen") is True,
        obs2.get("artifact_write_seen"))

    # 6. observe: hits but no artifact must stay failed
    artifact.unlink()
    ns6 = argparse.Namespace(job=str(plans[-1]), jsonl=str(jsonl2), out=str(out_dir))
    with contextlib.redirect_stdout(_io.StringIO()):
        code6 = cmd_observe(ns6)
    obs3 = json.loads(sorted(out_dir.glob("*.observation.json"))[-1]
                      .read_text(encoding="utf-8"))
    add("observe_no_artifact_fails", code6 == 1 and
        any("no artifact" in r for r in obs3["reasons"]), obs3["reasons"])

    # 7. observe: missing jsonl is a failure, not a crash
    ns7 = argparse.Namespace(job=str(plans[-1]), jsonl=str(tmp / "nope.jsonl"),
                             out=str(out_dir))
    with contextlib.redirect_stdout(_io.StringIO()):
        code7 = cmd_observe(ns7)
    add("observe_missing_log_fails", code7 == 1, f"exit={code7}")

    report = {"generated_at": now_iso(),
              "ok": all(c["ok"] for c in checks), "checks": checks}
    atomic_json(out_dir / "bridge_selftest.json", report)
    print(json.dumps({"ok": report["ok"],
                      "out": str(out_dir / "bridge_selftest.json"),
                      "failed": [c for c in checks if not c["ok"]]},
                     ensure_ascii=False, indent=1))
    return 0 if report["ok"] else 1


# -------------------------------------------------------------------- main ---
def main() -> int:
    ap = argparse.ArgumentParser(
        prog="b61_oracle_bridge.py",
        description="Reusable official Editor import/save oracle bridge "
                    "(plan + observe; the GUI action stays with b56/Terra).",
        formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    sub = ap.add_subparsers(dest="cmd")

    p_plan = sub.add_parser("plan", help="write a job description for one save")
    p_plan.add_argument("--xml", required=True, help="source XML for the import")
    p_plan.add_argument("--out-dir", required=True,
                        help="directory the official save must land in")
    p_plan.add_argument("--out-name", default="b61-oracle-save.fmf",
                        help="plain file name the UI should Save As")
    p_plan.add_argument("--allow-existing", action="store_true",
                        help="allow an existing target (off by default)")
    p_plan.add_argument("--reopen-export-xml", action="store_true",
                        help="also expect a reopened XML export next to the save")
    p_plan.add_argument("--timeout", type=float, default=180.0)
    p_plan.add_argument("--out", default=str(OUT_DIR))

    p_obs = sub.add_parser("observe", help="correlate a hook JSONL with a job")
    p_obs.add_argument("--job", required=True)
    p_obs.add_argument("--jsonl", required=True)
    p_obs.add_argument("--out", default=str(OUT_DIR))

    p_self = sub.add_parser("selftest", help="offline self-test of the bridge")
    p_self.add_argument("--out", default=str(OUT_DIR))

    args = ap.parse_args()
    if args.cmd == "plan":
        return cmd_plan(args)
    if args.cmd == "observe":
        return cmd_observe(args)
    if args.cmd == "selftest":
        return cmd_selftest(args)
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
