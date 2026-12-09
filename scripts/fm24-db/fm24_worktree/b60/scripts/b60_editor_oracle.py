#!/usr/bin/env python3
"""b60: offline request/response bridge around the official Editor validator.

Why this exists: on this host the Frida backend aborts natively before any
session is established ("Unable to locate the nt dll loader TLS routines"), so
in-process observation is unavailable. This CLI does NOT hook anything and does
NOT drive the GUI. It is a file-based protocol with the CUA operator:

  submit   write a request JSON into b60/requests (or --requests-dir)
  poll     look for a matching response JSON; report state honestly
  verify   check hashes/XML of the result the operator produced
  selftest offline tests using the already-captured real 3/3 + reopened XMLs

A "validation result" here is whatever the official Editor UI reported and
whatever FMF/XML the operator exported. It is not a function-level hook result
and must never be described as headless validation or a validator hook.

Usage:
  py -V:3.12 -I scripts/b60_editor_oracle.py --help
  py -V:3.12 -I scripts/b60_editor_oracle.py --selftest
  py -V:3.12 -I scripts/b60_editor_oracle.py submit \
      --input-fmf <path> --editor-pid 7652 --note "repeat validation"
  py -V:3.12 -I scripts/b60_editor_oracle.py poll --request <request.json> [--timeout 900]
  py -V:3.12 -I scripts/b60_editor_oracle.py verify --response <response.json>

Exit codes: 0 = success / result present and consistent,
            1 = check failed, timed out, or result marked failed/cancelled,
            2 = usage or fatal I/O error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUS_B60 = Path(r"<work-root>/fm24/scratch/dispatch_20261117/b60")
BUS_B56 = Path(r"<work-root>/fm24/scratch/dispatch_20261117/b56")
DEFAULT_REQUESTS_DIR = BUS_B60 / "requests"
DEFAULT_RESPONSES_DIR = BUS_B60 / "responses"
SCRATCH = ROOT / "scratch" / "b60_validator_hook"

EXPECTED_EDITOR_SHA256 = "b82ebe8e032f20171e813c02f53084dc0ac2c43bc8346beb742418efaadadab4"

# Real, already-captured L4 artifacts from b56 (read-only reference).
KNOWN_GOOD = {
    "verified_fmf": Path(
        r"<work-root>/fm24_worktree/b56/scratch/b56_cua/b56-invitation-v2-verified-1356.fmf"
    ),
    "verified_xml": Path(
        r"<work-root>/fm24_worktree/b56/scratch/b56_cua/b56-invitation-v2-verified-1356.xml"
    ),
    "reopened_xml": Path(
        r"<work-root>/fm24_worktree/b56/scratch/b56_cua/b56-invitation-v2-reopened-1403.xml"
    ),
}

RESULT_STATES = (
    "verified_pass",       # UI reported zones verified, no errors listed
    "verified_fail",       # UI reported rule errors
    "cancelled",           # operator cancelled / stopped
    "timeout",             # no response within the wait window
    "unknown",             # response present but UI outcome not recorded
)

ZONE_VERIFIED_RE = re.compile(r"(\d+)\s*/\s*(\d+)\s+Division Levels? Verified", re.I)


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def sha256_file(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def atomic_json(path: Path, obj: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def xm_root_tag(path: Path) -> str | None:
    try:
        for _event, el in ET.iterparse(str(path), events=("start",)):
            return el.tag
    except Exception:  # noqa: BLE001
        return None
    return None


def xml_summary(path: Path, limit_bytes: int = 40 * 1024 * 1024) -> dict:
    """Cheap structural summary: root tag, record-ish child counts, size, sha256."""
    info: dict = {
        "path": str(path),
        "exists": path.is_file(),
        "size": None,
        "sha256": None,
        "root_tag": None,
        "child_tags": {},
        "error": None,
    }
    if not path.is_file():
        info["error"] = "missing"
        return info
    try:
        info["size"] = path.stat().st_size
        if info["size"] > limit_bytes:
            info["error"] = "too_large_for_structural_scan"
            info["sha256"] = sha256_file(path)
            return info
        info["sha256"] = sha256_file(path)
        root = ET.parse(str(path)).getroot()
        info["root_tag"] = root.tag
        counts: dict[str, int] = {}
        for child in list(root):
            counts[child.tag] = counts.get(child.tag, 0) + 1
        info["child_tags"] = counts
    except Exception as exc:  # noqa: BLE001
        info["error"] = f"{type(exc).__name__}: {exc}"
    return info


def parse_zone_verdict(text: str | None) -> dict:
    """Extract 'N/M Division Levels Verified' from recorded UI text."""
    out = {"raw": text, "verified": None, "total": None, "all_verified": None}
    if not text:
        return out
    m = ZONE_VERIFIED_RE.search(text)
    if m:
        out["verified"] = int(m.group(1))
        out["total"] = int(m.group(2))
        out["all_verified"] = out["verified"] == out["total"] and out["total"] > 0
    return out


# ---------------------------------------------------------------------------
# submit
# ---------------------------------------------------------------------------
def cmd_submit(args) -> int:
    req_dir = Path(args.requests_dir)
    req_dir.mkdir(parents=True, exist_ok=True)

    input_fmf = Path(args.input_fmf) if args.input_fmf else None
    if input_fmf and not input_fmf.is_file():
        print(f"error: --input-fmf not found: {input_fmf}", file=sys.stderr)
        return 2

    stamp = datetime.now().strftime("%Y%m%dT%H%M%S")
    req_id = f"b60-oracle-{stamp}"
    request = {
        "id": req_id,
        "from": "b60",
        "to": ["b56"],
        "action": "run_official_test_rules_and_export",
        "kind": "oracle_validation_request",
        "status": "pending",
        "created_at": now_iso(),
        "editor": {
            "pid": int(args.editor_pid),
            "exe_sha256": EXPECTED_EDITOR_SHA256,
            "note": "must match the running Editor; CLI does not touch the process",
        },
        "input": {
            "fmf": str(input_fmf) if input_fmf else None,
            "fmf_sha256": sha256_file(input_fmf) if input_fmf and input_fmf.is_file() else None,
            "database": args.database,
            "note": args.note or "",
        },
        "operator_steps": [
            "Confirm the Editor window is the existing session (do not open a second instance).",
            "Load the referenced FMF (or keep the current equivalent state) and record the Database Changes count.",
            "Rules > Test Rules > All.",
            "Record the exact on-screen result text (e.g. '3/3 Division Levels Verified', or the error list).",
            "Export/Save As a NEW uniquely-named XML + FMF in the operator's own scratch directory (never overwrite an existing file).",
        ],
        "expected_response_schema": {
            "id": "<same id>",
            "from": "b56",
            "to": ["b60"],
            "status": "completed | failed | cancelled",
            "ui_result_text": "verbatim on-screen result",
            "database_changes": "integer or null",
            "exports": [
                {"kind": "xml|fmf", "path": "<absolute path>", "sha256": "<hex>"}
            ],
            "timestamp": "ISO8601 with offset",
            "notes": "free text",
            "screenshot_ref": "optional path or log reference",
        },
        "safety_notes": [
            "b60 performs no GUI, mouse, keyboard, screenshot or process action.",
            "Operator exports only to new uniquely-named files in their own scratch area.",
            "No Frida attach is involved; the Frida backend is recorded as unusable on this host.",
        ],
    }
    path = req_dir / f"{req_id}.json"
    if path.exists():
        print(f"error: request already exists: {path}", file=sys.stderr)
        return 2
    atomic_json(path, request)
    print(f"request: {path}")
    print(f"id     : {req_id}")
    print(f"input  : {input_fmf} sha256={request['input']['fmf_sha256']}")
    print("next   : operator writes <id>.json into b60/responses/ ; then poll/verify")
    return 0


# ---------------------------------------------------------------------------
# poll
# ---------------------------------------------------------------------------
def _load_json(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None


def find_response(req: dict, responses_dir: Path) -> Path | None:
    direct = responses_dir / f"{req['id']}.json"
    if direct.is_file():
        return direct
    for cand in sorted(responses_dir.glob("*.json")):
        data = _load_json(cand)
        if data and data.get("id") == req.get("id"):
            return cand
    return None


def cmd_poll(args) -> int:
    req_path = Path(args.request)
    req = _load_json(req_path)
    if req is None:
        print(f"error: cannot read request: {req_path}", file=sys.stderr)
        return 2
    responses_dir = Path(args.responses_dir)
    deadline = time.monotonic() + float(args.timeout)
    announced = False
    while True:
        found = find_response(req, responses_dir)
        if found:
            resp = _load_json(found) or {}
            status = str(resp.get("status", "unknown")).lower()
            state = {
                "completed": "verified_pass" if resp.get("ui_result_text") else "unknown",
                "failed": "verified_fail",
                "cancelled": "cancelled",
            }.get(status, "unknown")
            out = {
                "request": str(req_path),
                "response": str(found),
                "state": state,
                "status": status,
                "ui_result_text": resp.get("ui_result_text"),
                "zone": parse_zone_verdict(resp.get("ui_result_text")),
                "exports": resp.get("exports") or [],
                "ts": now_iso(),
            }
            atomic_json(Path(args.out) if args.out else SCRATCH / "last_poll.json", out)
            print(f"response : {found}")
            print(f"status   : {status} -> state={state}")
            print(f"ui_result: {resp.get('ui_result_text')}")
            z = out["zone"]
            if z["all_verified"] is not None:
                print(f"zones    : {z['verified']}/{z['total']} all_verified={z['all_verified']}")
            for e in out["exports"]:
                print(f"export   : {e.get('kind')} {e.get('path')} {e.get('sha256')}")
            return 0 if status == "completed" else 1
        if time.monotonic() >= deadline:
            out = {
                "request": str(req_path),
                "response": None,
                "state": "timeout",
                "waited_s": args.timeout,
                "ts": now_iso(),
            }
            atomic_json(Path(args.out) if args.out else SCRATCH / "last_poll.json", out)
            print(f"state    : timeout after {args.timeout}s (no response in {responses_dir})")
            print("note     : timeout is a real outcome, not a failure of the bridge")
            return 1
        if not announced:
            print(f"waiting for {responses_dir / (req['id'] + '.json')} ...")
            announced = True
        time.sleep(max(1.0, float(args.interval)))


# ---------------------------------------------------------------------------
# verify
# ---------------------------------------------------------------------------
def cmd_verify(args) -> int:
    resp_path = Path(args.response)
    resp = _load_json(resp_path)
    if resp is None:
        print(f"error: cannot read response: {resp_path}", file=sys.stderr)
        return 2

    ok = True
    report: dict = {
        "response": str(resp_path),
        "checked_at": now_iso(),
        "status": resp.get("status"),
        "ui_result_text": resp.get("ui_result_text"),
        "zone": parse_zone_verdict(resp.get("ui_result_text")),
        "exports": [],
        "checks": {},
    }

    # status must be a completed run; failed/cancelled/unknown are real outcomes
    # but they can never be reported as a consistent pass.
    status = str(resp.get("status", "")).lower()
    report["checks"]["status_completed"] = status == "completed"
    ok = ok and report["checks"]["status_completed"]

    # UI text / zone consistency
    z = report["zone"]
    if z["total"] is not None:
        consistent = z["all_verified"] and status == "completed"
        report["checks"]["zone_matches_status"] = consistent
        ok = ok and consistent
    else:
        report["checks"]["zone_parsed"] = False
        ok = False

    # exports: file must exist and hash must match what the operator recorded
    for e in resp.get("exports") or []:
        p = Path(str(e.get("path", "")))
        entry = {"declared": e, "exists": p.is_file(), "hash_match": None,
                 "size": None, "structural": None}
        if p.is_file():
            entry["size"] = p.stat().st_size
            actual = sha256_file(p)
            entry["actual_sha256"] = actual
            entry["hash_match"] = (actual == str(e.get("sha256", "")).lower())
            if str(e.get("kind", "")).lower() == "xml":
                entry["structural"] = xml_summary(p)
        else:
            entry["hash_match"] = False
        ok = ok and bool(entry["hash_match"])
        report["exports"].append(entry)

    if not report["exports"]:
        report["checks"]["exports_present"] = False
        ok = False
    else:
        report["checks"]["exports_present"] = True

    report["verdict"] = "consistent" if ok else "inconsistent"
    out_path = Path(args.out) if args.out else SCRATCH / "last_verify.json"
    atomic_json(out_path, report)

    for k, v in report["checks"].items():
        print(f"  {'PASS' if v else 'FAIL'} {k}")
    for e in report["exports"]:
        print(
            f"  export {e['declared'].get('kind')}: exists={e['exists']} "
            f"hash_match={e['hash_match']} size={e['size']}"
        )
        st = e.get("structural")
        if st:
            print(f"    root={st.get('root_tag')} children={st.get('child_tags')}")
    print(f"verdict  : {report['verdict']}")
    print(f"report   : {out_path}")
    return 0 if ok else 1


# ---------------------------------------------------------------------------
# selftest (offline; uses the real already-captured b56 XMLs read-only)
# ---------------------------------------------------------------------------
def cmd_selftest(args) -> int:
    notes: list[str] = []
    ok = True

    def need(cond: bool, msg: str) -> None:
        nonlocal ok
        notes.append(f"{'PASS' if cond else 'FAIL'} {msg}")
        if not cond:
            ok = False

    scratch = Path(args.out) if args.out else SCRATCH / "oracle_selftest"
    if scratch.exists():
        import shutil

        shutil.rmtree(scratch)
    scratch.mkdir(parents=True)

    # 1. zone parser
    need(parse_zone_verdict("3/3 Division Levels Verified")["all_verified"] is True,
         "zone parser: 3/3 verified")
    need(parse_zone_verdict("2/3 Division Levels Verified")["all_verified"] is False,
         "zone parser: 2/3 not all verified")
    need(parse_zone_verdict(None)["total"] is None, "zone parser: None safe")
    need(parse_zone_verdict("1 / 2 division levels verified".upper())["total"] == 2,
         "zone parser: spacing/case tolerant")

    # 2. xml summary on the real captured artifacts
    vx = KNOWN_GOOD["verified_xml"]
    rx = KNOWN_GOOD["reopened_xml"]
    if vx.is_file():
        s1 = xml_summary(vx)
        need(s1["error"] is None and s1["root_tag"] is not None,
             f"xml summary parses verified xml (root={s1['root_tag']})")
        need(bool(s1["child_tags"]), "xml summary reports child tags")
        if rx.is_file():
            s2 = xml_summary(rx)
            need(s1["sha256"] == s2["sha256"],
                 "verified export and reopened export are byte-identical (real L4 evidence)")
            need(s1["root_tag"] == s2["root_tag"], "same root tag after reopen")
    else:
        notes.append("SKIP real b56 XMLs not present; xml summary not exercised")

    # 3. submit -> poll -> verify closed loop over a fake operator
    req_dir = scratch / "requests"
    resp_dir = scratch / "responses"
    args2 = argparse.Namespace(
        requests_dir=str(req_dir), input_fmf=None, editor_pid=7652,
        database="24.3.0", note="selftest", responses_dir=str(resp_dir),
    )
    rc = cmd_submit(args2)
    need(rc == 0, f"submit rc={rc}")
    reqs = sorted(req_dir.glob("*.json"))
    need(len(reqs) == 1, "submit wrote exactly one request")
    req = _load_json(reqs[0]) if reqs else {}
    need(req.get("kind") == "oracle_validation_request", "request kind is oracle (not hook)")
    need("Frida" in json.dumps(req.get("safety_notes", [])), "request declares no-Frida safety")

    # operator response
    export_xml = scratch / "operator_export.xml"
    export_xml.write_text('<?xml version="1.0"?><record><list id="1"/></record>', encoding="utf-8")
    resp = {
        "id": req.get("id"),
        "from": "b56",
        "to": ["b60"],
        "status": "completed",
        "ui_result_text": "3/3 Division Levels Verified",
        "database_changes": 10997,
        "exports": [{"kind": "xml", "path": str(export_xml),
                     "sha256": sha256_file(export_xml)}],
        "timestamp": now_iso(),
    }
    atomic_json(resp_dir / f"{req.get('id')}.json", resp)

    args3 = argparse.Namespace(
        request=str(reqs[0]), responses_dir=str(resp_dir), timeout=5,
        interval=1, out=str(scratch / "poll.json"),
    )
    rc = cmd_poll(args3)
    need(rc == 0, f"poll rc={rc}")
    poll = _load_json(scratch / "poll.json") or {}
    need(poll.get("state") == "verified_pass", f"poll state={poll.get('state')}")
    need((poll.get("zone") or {}).get("all_verified") is True, "poll extracted zone verdict")

    args4 = argparse.Namespace(response=str(resp_dir / f"{req.get('id')}.json"),
                               out=str(scratch / "verify.json"))
    rc = cmd_verify(args4)
    need(rc == 0, f"verify rc={rc}")
    ver = _load_json(scratch / "verify.json") or {}
    need(ver.get("verdict") == "consistent", f"verify verdict={ver.get('verdict')}")

    # 4. tampered export hash must fail verify
    resp_bad = dict(resp)
    resp_bad["exports"] = [{"kind": "xml", "path": str(export_xml), "sha256": "0" * 64}]
    bad_path = scratch / "bad_response.json"
    atomic_json(bad_path, resp_bad)
    args5 = argparse.Namespace(response=str(bad_path), out=str(scratch / "verify_bad.json"))
    rc = cmd_verify(args5)
    need(rc == 1, f"tampered hash rejected rc={rc}")

    # 5. failed status must not pass verify
    resp_fail = dict(resp, status="failed", ui_result_text="2/3 Division Levels Verified")
    fail_path = scratch / "fail_response.json"
    atomic_json(fail_path, resp_fail)
    args6 = argparse.Namespace(response=str(fail_path), out=str(scratch / "verify_fail.json"))
    rc = cmd_verify(args6)
    need(rc == 1, f"failed-status response rejected rc={rc}")

    # 6. poll timeout is reported, not hung
    args7 = argparse.Namespace(
        request=str(reqs[0]), responses_dir=str(scratch / "empty_responses"),
        timeout=2, interval=1, out=str(scratch / "poll_timeout.json"),
    )
    (scratch / "empty_responses").mkdir(exist_ok=True)
    rc = cmd_poll(args7)
    need(rc == 1, f"poll timeout rc={rc}")
    need((_load_json(scratch / "poll_timeout.json") or {}).get("state") == "timeout",
         "timeout state recorded")

    # 7. cancelled status
    resp_cancel = dict(resp, status="cancelled", ui_result_text=None)
    cancel_path = scratch / "cancel_response.json"
    atomic_json(cancel_path, resp_cancel)
    args8 = argparse.Namespace(response=str(cancel_path), out=str(scratch / "verify_cancel.json"))
    rc = cmd_verify(args8)
    need(rc == 1, f"cancelled response rejected rc={rc}")

    for n in notes:
        print("  " + n)
    print("selftest:", "PASS" if ok else "FAIL")
    print(f"selftest artifacts: {scratch}")
    return 0 if ok else 1


# ---------------------------------------------------------------------------
def main() -> int:
    ap = argparse.ArgumentParser(
        description="File-based oracle bridge to the official Editor validator (b60, no hooks).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    ap.add_argument("--check", action="store_true", help="offline self checks and exit")
    ap.add_argument("--selftest", action="store_true", help="offline selftest")
    ap.add_argument("--out", default=None, help="artifact path for the chosen subcommand")
    sub = ap.add_subparsers(dest="cmd")

    s = sub.add_parser("submit", help="write a validation request for the operator")
    s.add_argument("--input-fmf", default=None)
    s.add_argument("--editor-pid", type=int, default=7652)
    s.add_argument("--database", default=None)
    s.add_argument("--note", default=None)
    s.add_argument("--requests-dir", default=str(DEFAULT_REQUESTS_DIR))
    s.set_defaults(func=cmd_submit)

    p = sub.add_parser("poll", help="wait for the operator response")
    p.add_argument("--request", required=True)
    p.add_argument("--responses-dir", default=str(DEFAULT_RESPONSES_DIR))
    p.add_argument("--timeout", type=float, default=900)
    p.add_argument("--interval", type=float, default=5)
    p.add_argument("--out", default=str(SCRATCH / "last_poll.json"))
    p.set_defaults(func=cmd_poll)

    v = sub.add_parser("verify", help="verify a response's hashes and XML structure")
    v.add_argument("--response", required=True)
    v.add_argument("--out", default=str(SCRATCH / "last_verify.json"))
    v.set_defaults(func=cmd_verify)

    args = ap.parse_args()

    if args.selftest:
        return cmd_selftest(args)
    if args.check or args.cmd is None:
        print("b60 editor oracle --check (offline)")
        print(f"  worktree : {ROOT}")
        print(f"  requests : {DEFAULT_REQUESTS_DIR}")
        print(f"  responses: {DEFAULT_RESPONSES_DIR}")
        missing = [k for k, p in KNOWN_GOOD.items() if not p.is_file()]
        print(f"  reference artifacts present: {len(KNOWN_GOOD) - len(missing)}/{len(KNOWN_GOOD)}"
              + (f" (missing: {', '.join(missing)})" if missing else ""))
        blocked = (BUS_B60 / "native_abort_20261117_1430.json").is_file()
        print(f"  frida backend known-bad: {blocked} (this bridge does not use Frida)")
        if args.check:
            return 0 if not missing else 1
        ap.print_help()
        return 0
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
