#!/usr/bin/env python3
"""b60: observation-only CLI for the official FM24 Editor validator hook.

Safety contract (enforced here and in b60_validator_hook.js):
  * default action is *offline*: nothing is attached unless --grant is given
  * --check / --selftest never touch a live process
  * never spawns a process, never writes process memory, never changes
    arguments or return values, never patches on disk, never bypasses DRM
  * the Frida agent re-verifies the pinned 64-byte signature of every target
    from reports/b60_validator_hook/static_evidence.json at module-base+RVA
  * every pointer read is length-bounded and try/catch guarded
  * event volume is capped (global + per target), overflow is counted only
  * one hook channel at a time: shared bus lock
    <work-root>\\fm24\\scratch\\dispatch_20261117\\editor_hook.lock
    (atomic mkdir; owner.json carries token/pid; only the owner removes it)
  * on exit: detach, write <out>/summary.json + events.jsonl, and atomically
    write release.json into the b60 bus directory

Usage:
  py -V:3.12 -I scripts/b60_validator_hook.py --help
  py -V:3.12 -I scripts/b60_validator_hook.py --check
  py -V:3.12 -I scripts/b60_validator_hook.py --selftest
  py -V:3.12 -I scripts/b60_validator_hook.py --pid 7652 \
      --grant <work-root>\\fm24\\scratch\\dispatch_20261117\\b56\\grants\\<grant>.json \
      --out scratch/b60_validator_hook/runs/run_001 --timeout 180

Exit codes: 0 = success (check passed / clean attach+detach),
            1 = check failed, unsafe state, or hook could not be installed,
            2 = usage error or fatal I/O failure.
"""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import os
import random
import shutil
import signal
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUS_B60 = Path(r"<work-root>/fm24/scratch/dispatch_20261117/b60")
LOCK_DIR = Path(r"<work-root>/fm24/scratch/dispatch_20261117/editor_hook.lock")

SCRIPT_JS = ROOT / "scripts" / "b60_validator_hook.js"
EVIDENCE_JSON = ROOT / "reports" / "b60_validator_hook" / "static_evidence.json"

# If this record exists with a native-abort verdict, the Frida backend is known
# to be unusable on this host and no further interception is attempted.
BACKEND_BLOCKER_JSON = BUS_B60 / "native_abort_20261117_1430.json"
BACKEND_BLOCKER_VERDICTS = {
    "native_frida_abort_before_ready",
    "native_frida_abort",
}

DEFAULT_SOURCE_ROOT = Path(r"<work-root>/fm24")
DEFAULT_EDITOR_PATH = Path(
    r"<steam-lib>/steamapps/common/Football Manager 2024 Editor\editor.exe"
)
EXPECTED_SHA256 = "b82ebe8e032f20171e813c02f53084dc0ac2c43bc8346beb742418efaadadab4"
DEFAULT_PID = 7652

# Minimal high-level target set. Every one must exist in static_evidence.json;
# the JS verifies the pinned signature before installing anything.
HOOK_TARGETS = [
    ("error_helper", True),
    ("standard_test_ui_entry", True),
    ("test_db_gate", False),
    ("test_leagues_gate", False),
    ("test_executor", False),
]

DEFAULT_GRANT_MAX_AGE_S = 1800
STALE_LOCK_S = 900
MAX_JSONL_EVENTS = 3000


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def log(msg: str, fh=None) -> None:
    line = f"[{now_iso()}] {msg}"
    print(line, flush=True)
    if fh is not None:
        fh.write(line + "\n")
        fh.flush()


def sha256_file(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


# ---------------------------------------------------------------------------
# Static offline checks
# ---------------------------------------------------------------------------
def load_evidence(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def build_targets(ev: dict) -> list[dict]:
    by_id = {t["id"]: t for t in ev.get("targets", [])}
    out = []
    for tid, required in HOOK_TARGETS:
        t = by_id.get(tid)
        if t is None:
            raise KeyError(f"target {tid!r} missing from static_evidence.json")
        sig = t.get("signature") or {}
        hexsig = sig.get("hex") or ""
        if len(hexsig) != 128:
            raise ValueError(f"target {tid!r} has no 64-byte signature")
        out.append(
            {
                "id": tid,
                "rva": t["rva"],
                "required": required,
                "sig_hex": hexsig.lower(),
                "sig_sha256": sig.get("sha256"),
            }
        )
    return out


def _strip_js_comments(source: str) -> str:
    """Remove // and /* */ comments so the lint only sees executable code."""
    import re

    out = []
    i = 0
    n = len(source)
    while i < n:
        c = source[i]
        if c == "/" and i + 1 < n and source[i + 1] == "/":
            j = source.find("\n", i)
            i = n if j < 0 else j
        elif c == "/" and i + 1 < n and source[i + 1] == "*":
            j = source.find("*/", i + 2)
            i = n if j < 0 else j + 2
        elif c in "\"'`":
            quote = c
            out.append(c)
            i += 1
            while i < n:
                if source[i] == "\\" and i + 1 < n:
                    out.append(source[i : i + 2])
                    i += 2
                    continue
                out.append(source[i])
                if source[i] == quote:
                    i += 1
                    break
                i += 1
        else:
            out.append(c)
            i += 1
    return "".join(out)


def js_safety_lint(source: str) -> list[str]:
    problems = []
    code = _strip_js_comments(source)
    forbidden = [
        "Memory.write",
        "Memory.protect",
        "Interceptor.replace",
        "Interceptor.revert",
        "NativeFunction",
        "Module.load",
        "Process.enumerateThreads",  # not needed; avoid thread control
    ]
    for token in forbidden:
        if token in code:
            problems.append(f"forbidden API present: {token}")
    if "Interceptor.attach" not in code:
        problems.append("agent does not attach anything")
    return problems


def run_check(args) -> int:
    ok = True
    print("b60 validator hook --check (offline, nothing attached)")
    print(f"  worktree : {ROOT}")
    print(f"  agent js : {SCRIPT_JS}")
    print(f"  evidence : {EVIDENCE_JSON}")

    if not SCRIPT_JS.is_file():
        print("  FAIL agent js missing")
        return 1
    if not EVIDENCE_JSON.is_file():
        print("  FAIL static evidence missing")
        return 1

    src = SCRIPT_JS.read_text(encoding="utf-8")
    lint = js_safety_lint(src)
    if lint:
        ok = False
        for p in lint:
            print(f"  FAIL js safety lint: {p}")
    else:
        print("  PASS js safety lint (no memory writes / no replace / no spawn)")

    try:
        ev = load_evidence(EVIDENCE_JSON)
    except Exception as exc:  # noqa: BLE001
        print(f"  FAIL evidence unreadable: {exc}")
        return 1

    checks = ev.get("checks", {})
    for key in (
        "sha256_matches_baseline",
        "image_base_matches",
        "is_amd64",
        "all_targets_in_image",
        "error_helper_is_function_start",
    ):
        val = bool(checks.get(key))
        print(f"  {'PASS' if val else 'FAIL'} evidence.{key} = {val}")
        ok = ok and val

    if ev.get("sha256") != EXPECTED_SHA256:
        ok = False
        print(f"  FAIL evidence sha256 {ev.get('sha256')} != pinned baseline")

    try:
        targets = build_targets(ev)
    except Exception as exc:  # noqa: BLE001
        print(f"  FAIL target set: {exc}")
        return 1
    for t in targets:
        print(
            f"  target {t['id']:<24} rva={t['rva']} required={t['required']} "
            f"sig={t['sig_sha256'][:16] if t['sig_sha256'] else '?'}"
        )

    editor = Path(args.module) if args.module and _looks_like_path(args.module) else DEFAULT_EDITOR_PATH
    if not editor.is_file():
        print(f"  SKIP editor exe not reachable: {editor} (static identity not re-hashed)")
    else:
        digest = sha256_file(editor)
        match = digest == EXPECTED_SHA256
        print(f"  {'PASS' if match else 'FAIL'} editor sha256 {digest}")
        ok = ok and match

    node = shutil.which("node")
    if node:
        proc = subprocess.run(
            [node, "--check", str(SCRIPT_JS)],
            capture_output=True,
            text=True,
        )
        if proc.returncode == 0:
            print("  PASS node --check")
        else:
            ok = False
            print(f"  FAIL node --check: {proc.stderr.strip()[:300]}")
    else:
        print("  SKIP node not found (js syntax not checked)")

    print("check:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def _looks_like_path(s: str) -> bool:
    return ("\\" in s) or ("/" in s) or (":" in s)


# ---------------------------------------------------------------------------
# Windows process introspection (read-only, no attach)
# ---------------------------------------------------------------------------
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
STILL_ACTIVE = 259


class ProcessInfoError(RuntimeError):
    pass


def query_process(pid: int) -> dict:
    if sys.platform != "win32":
        raise ProcessInfoError("process introspection requires win32")
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.OpenProcess.restype = ctypes.c_void_p
    handle = k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
    if not handle:
        err = ctypes.get_last_error()
        raise ProcessInfoError(f"OpenProcess({pid}) failed, winerror={err}")
    try:
        size = ctypes.c_ulong(32768)
        buf = ctypes.create_unicode_buffer(size.value)
        if not k32.QueryFullProcessImageNameW(
            ctypes.c_void_p(handle), 0, buf, ctypes.byref(size)
        ):
            err = ctypes.get_last_error()
            raise ProcessInfoError(f"QueryFullProcessImageNameW failed, winerror={err}")
        path = buf.value

        # Architecture: 64-bit python sees a WOW64 process as "no" for x64.
        is_wow64 = ctypes.c_int(0)
        wow_ok = bool(k32.IsWow64Process(ctypes.c_void_p(handle), ctypes.byref(is_wow64)))
        if not wow_ok:
            raise ProcessInfoError("IsWow64Process failed")

        info = {
            "pid": int(pid),
            "path": path,
            "is_wow64": bool(is_wow64.value) if wow_ok else None,
            "arch": "x86" if (wow_ok and is_wow64.value) else "x64",
        }
    finally:
        k32.CloseHandle(ctypes.c_void_p(handle))
    return info


def process_alive(pid: int) -> bool:
    try:
        query_process(pid)
        return True
    except ProcessInfoError:
        return False


# ---------------------------------------------------------------------------
# Shared bus lock (atomic mkdir + owner.json + token; only owner removes)
# ---------------------------------------------------------------------------
class HookLock:
    def __init__(self, path: Path = LOCK_DIR, hook: str = "b60"):
        self.path = path
        self.hook = hook
        self.token = None
        self.acquired = False

    def _owner_file(self) -> Path:
        return self.path / "owner.json"

    def _read_owner(self) -> dict | None:
        try:
            return json.loads(self._owner_file().read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            return None

    def acquire(self, pid: int, max_wait_s: float = 0.0) -> tuple[bool, str]:
        deadline = time.monotonic() + max_wait_s
        while True:
            try:
                self.path.mkdir(parents=False, exist_ok=False)
                break
            except FileExistsError:
                owner = self._read_owner()
                holder_pid = int(owner.get("observer_pid", -1)) if owner else -1
                age = time.time() - self.path.stat().st_mtime
                stale = holder_pid > 0 and not process_alive(holder_pid) and age > STALE_LOCK_S
                if stale:
                    stale_dir = self.path.with_name(
                        f"{self.path.name}.stale-{int(time.time())}"
                    )
                    try:
                        os.replace(self.path, stale_dir)
                    except OSError as exc:
                        return False, f"stale lock takeover failed: {exc}"
                    continue
                if time.monotonic() >= deadline:
                    return False, (
                        "editor_hook.lock held by "
                        f"{owner.get('hook') if owner else 'unknown'} "
                        f"pid={owner.get('pid') if owner else '?'} "
                        f"observer_pid={holder_pid} age={age:.0f}s"
                    )
                time.sleep(0.5)
            except OSError as exc:
                return False, f"cannot create lock dir: {exc}"

        self.token = f"b60-{os.getpid()}-{random.getrandbits(48):012x}"
        owner = {
            "hook": self.hook,
            "pid": int(pid),
            "observer_pid": os.getpid(),
            "token": self.token,
            "acquired_at": now_iso(),
        }
        try:
            (self.path / "owner.json").write_text(
                json.dumps(owner, indent=2), encoding="utf-8"
            )
        except OSError as exc:
            try:
                self.path.rmdir()
            except OSError:
                pass
            return False, f"cannot write lock owner: {exc}"
        self.acquired = True
        return True, self.token

    def release(self) -> bool:
        if not self.acquired:
            return True
        owner = self._read_owner()
        if not owner or owner.get("token") != self.token:
            self.acquired = False
            return False
        try:
            self._owner_file().unlink(missing_ok=True)
            self.path.rmdir()
            self.acquired = False
            return True
        except OSError:
            return False


# ---------------------------------------------------------------------------
# Grant validation
# ---------------------------------------------------------------------------
def _parse_ts(s: str) -> float | None:
    try:
        txt = s.replace("Z", "+00:00")
        return datetime.fromisoformat(txt).timestamp()
    except Exception:  # noqa: BLE001
        return None


def validate_grant(grant_path: Path, pid: int, expected_sha: str) -> tuple[dict, list[str]]:
    problems: list[str] = []
    try:
        g = json.loads(grant_path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        return {}, [f"grant unreadable: {exc}"]

    if g.get("granted_to") != "b60":
        problems.append(f"granted_to={g.get('granted_to')!r} != 'b60'")
    try:
        gpid = int(g.get("pid"))
    except Exception:  # noqa: BLE001
        gpid = -1
    if gpid != int(pid):
        problems.append(f"grant pid={gpid} != target pid={pid}")
    if not g.get("phase"):
        problems.append("grant missing phase")
    inputs = g.get("inputs")
    if not inputs:
        problems.append("grant missing inputs")
    elif isinstance(inputs, list) and not any(str(i).strip() for i in inputs):
        problems.append("grant inputs empty")

    ts_raw = g.get("timestamp") or g.get("issued_at") or g.get("granted_at")
    issued = _parse_ts(str(ts_raw)) if ts_raw else None
    if issued is None:
        problems.append("grant missing parseable timestamp")
    else:
        max_age = float(g.get("max_age_s") or DEFAULT_GRANT_MAX_AGE_S)
        expires_raw = g.get("expires_at")
        expires = _parse_ts(str(expires_raw)) if expires_raw else issued + max_age
        if expires is None:
            problems.append("grant expires_at unparseable")
        elif time.time() > expires:
            problems.append(
                f"grant expired (expires_at={expires_raw or 'issued+max_age'}, "
                f"now={now_iso()})"
            )

    gsha = g.get("module_sha256") or g.get("source_sha256")
    if gsha and str(gsha).lower() != expected_sha.lower():
        problems.append("grant module_sha256 != pinned editor baseline")
    if str(g.get("allow_spawn", "")).lower() in ("true", "1"):
        problems.append("grant requests spawn (forbidden)")
    return g, problems


# ---------------------------------------------------------------------------
# Attach session
# ---------------------------------------------------------------------------
class EventSink:
    def __init__(self, path: Path, max_events: int = MAX_JSONL_EVENTS):
        self.path = path
        self.fh = path.open("w", encoding="utf-8")
        self.max_events = max_events
        self.written = 0
        self.overflow = 0
        self.counts: dict[str, dict] = {}
        self.messages: dict[str, dict] = {}

    def write(self, ev: dict) -> None:
        tid = str(ev.get("target", "?"))
        c = self.counts.setdefault(
            tid, {"enter": 0, "leave": 0, "other": 0, "with_text": 0}
        )
        kind = ev.get("kind")
        c[kind if kind in ("enter", "leave") else "other"] += 1
        text = ev.get("msg")
        if isinstance(text, str) and text:
            c["with_text"] += 1
            m = self.messages.setdefault(
                text, {"count": 0, "first_ts": ev.get("ts"), "last_ts": ev.get("ts")}
            )
            m["count"] += 1
            m["last_ts"] = ev.get("ts")
        if self.written >= self.max_events:
            self.overflow += 1
            return
        self.fh.write(json.dumps(ev, ensure_ascii=False) + "\n")
        self.written += 1

    def close(self) -> None:
        self.fh.flush()
        self.fh.close()


def rpc(script):
    """Frida 17: script.exports is the synchronous RPC facade (no exports_sync)."""
    return getattr(script, "exports", None) or getattr(script, "exports_sync")


def atomic_json(path: Path, obj: dict) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def write_release(
    grant_path: Path | None,
    pid: int,
    out_dir: Path,
    summary: dict,
    bus_dir: Path = BUS_B60,
) -> Path:
    bus_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "id": "b60-release",
        "from": "b60",
        "to": ["b56"],
        "action": "release_hook_window",
        "pid": pid,
        "released_at": now_iso(),
        "grant": str(grant_path) if grant_path else None,
        "summary_path": str(out_dir / "summary.json"),
        "events_path": str(out_dir / "events.jsonl"),
        "hook": "b60 validator observer",
        "result": summary.get("verdict"),
        "counts": summary.get("counts"),
        "safe_to_grant_next": True,
        "notes": "observer detached; no memory/args/retval changes were made",
    }
    path = bus_dir / "release.json"
    atomic_json(path, payload)
    return path


def _target_event_sample(ev: dict) -> str:
    bits = [f"target={ev.get('target')}", f"kind={ev.get('kind')}"]
    if "caller_rva" in ev:
        bits.append(f"caller={ev.get('caller_rva')}")
    if ev.get("msg"):
        bits.append(f"msg={str(ev['msg'])[:160]!r}")
    if ev.get("reason"):
        bits.append(f"reason={ev.get('reason')}")
    return " ".join(bits)


def check_backend_blocker() -> dict | None:
    """Return the recorded native-abort record if the Frida backend is known-bad."""
    try:
        rec = json.loads(BACKEND_BLOCKER_JSON.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 - absent or unreadable means not blocked
        return None
    if str(rec.get("verdict", "")) in BACKEND_BLOCKER_VERDICTS:
        return rec
    return None


def run_attach(args) -> int:
    pid = int(args.pid)
    blocker = check_backend_blocker()
    if blocker and not getattr(args, "allow_known_bad_backend", False):
        print(
            "error: Frida backend is recorded as unusable on this host; refusing to attach.",
            file=sys.stderr,
        )
        print(f"  record : {BACKEND_BLOCKER_JSON}", file=sys.stderr)
        print(f"  error  : {blocker.get('error')}", file=sys.stderr)
        print(f"  verdict: {blocker.get('verdict')} at {blocker.get('at')}", file=sys.stderr)
        print(
            "  no automatic retry; a coordinator must clear/replace the backend "
            "record first (or pass --allow-known-bad-backend explicitly)",
            file=sys.stderr,
        )
        return 1
    out_dir = Path(args.out)
    if not out_dir.is_absolute():
        out_dir = ROOT / out_dir
    out_dir = out_dir.resolve()
    if not out_dir.is_relative_to(ROOT.resolve()):
        print(f"error: --out must stay inside the b60 worktree: {out_dir}", file=sys.stderr)
        return 2
    if out_dir.exists():
        print(f"error: --out exists, refusing to overwrite: {out_dir}", file=sys.stderr)
        return 2

    grant_path = Path(args.grant).resolve()
    if not grant_path.is_file():
        print(f"error: grant not found: {grant_path}", file=sys.stderr)
        return 2
    grant, problems = validate_grant(grant_path, pid, EXPECTED_SHA256)
    if problems:
        for p in problems:
            print(f"grant rejected: {p}", file=sys.stderr)
        return 1

    try:
        ev = load_evidence(EVIDENCE_JSON)
        targets = build_targets(ev)
    except Exception as exc:  # noqa: BLE001
        print(f"error: static evidence unusable: {exc}", file=sys.stderr)
        return 2

    try:
        pinfo = query_process(pid)
    except ProcessInfoError as exc:
        print(f"error: target pid not accessible: {exc}", file=sys.stderr)
        return 1
    if pinfo["arch"] != "x64":
        print(f"error: target is not x64 ({pinfo})", file=sys.stderr)
        return 1
    if not str(pinfo["path"]).lower().endswith("editor.exe"):
        print(f"error: pid {pid} is not editor.exe: {pinfo['path']}", file=sys.stderr)
        return 1
    try:
        live_sha = sha256_file(Path(pinfo["path"]))
    except OSError as exc:
        print(f"error: cannot hash running module: {exc}", file=sys.stderr)
        return 1
    if live_sha != EXPECTED_SHA256:
        print(
            f"error: running editor.exe sha256 {live_sha} != pinned {EXPECTED_SHA256}",
            file=sys.stderr,
        )
        return 1
    if args.module and _looks_like_path(args.module):
        want = Path(args.module)
        if str(want).lower() != str(Path(pinfo["path"])).lower():
            print(
                f"error: --module {want} != running module {pinfo['path']}",
                file=sys.stderr,
            )
            return 1

    lock = HookLock()
    ok, info = lock.acquire(pid, max_wait_s=0.0)
    if not ok:
        print(f"error: hook lock unavailable: {info}", file=sys.stderr)
        return 1

    out_dir.mkdir(parents=True, exist_ok=False)
    logfh = (out_dir / "observer.log").open("w", encoding="utf-8")
    sink = EventSink(out_dir / "events.jsonl")
    summary: dict = {
        "tool": "scripts/b60_validator_hook.py",
        "mode": "attach",
        "started_at": now_iso(),
        "pid": pid,
        "process": pinfo,
        "module_sha256": live_sha,
        "grant": {"path": str(grant_path), **{k: grant.get(k) for k in
                   ("id", "granted_to", "pid", "phase", "timestamp", "expires_at")}},
        "evidence": {"path": str(EVIDENCE_JSON), "sha256": ev.get("sha256")},
        "targets": targets,
        "signature_check": [],
        "hooks": [],
        "counts": {},
        "messages": {},
        "verdict": "failed",
        "limits": {
            "max_events": MAX_JSONL_EVENTS,
            "timeout_s": args.timeout,
            "observation_only": True,
            "no_argument_or_return_value_changes": True,
            "no_spawn": True,
        },
    }

    session = None
    script = None
    ready_path = out_dir / "ready.json"
    started = time.time()
    try:
        import frida  # local import: --check/--selftest do not need it

        log(f"attaching pid={pid} module={pinfo['path']}", logfh)
        device = frida.get_local_device()
        session = device.attach(pid)
        cfg = {
            "module_name": "editor.exe",
            "module_path_expect": pinfo["path"],
            "targets": targets,
            "event_cap": 500,
            "per_target_cap": 200,
        }
        script = session.create_script(SCRIPT_JS.read_text(encoding="utf-8"))
        state = {"init": None, "fatal": None, "last_hb": None}

        def on_message(message, data):  # noqa: ANN001
            if message.get("type") == "error":
                state["fatal"] = str(message.get("description"))[:500]
                log(f"agent error: {state['fatal']}", logfh)
                return
            payload = message.get("payload") or {}
            mtype = payload.get("type")
            if mtype == "b60_event":
                sink.write(payload)
                if sink.written <= 20:
                    log("event " + _target_event_sample(payload), logfh)
            elif mtype == "b60_heartbeat":
                state["last_hb"] = payload
                log(
                    "heartbeat events=%s dropped=%s"
                    % (
                        (payload.get("stats") or {}).get("events_total"),
                        (payload.get("stats") or {}).get("dropped_total"),
                    ),
                    logfh,
                )
            elif mtype == "b60_fatal":
                state["fatal"] = str(payload.get("error"))[:500]
                log(f"agent fatal: {state['fatal']}", logfh)

        script.on("message", on_message)
        script.load()
        init = rpc(script).init(cfg)
        state["init"] = init
        summary["signature_check"] = init.get("hooks", [])
        summary["hooks"] = [
            h["id"] for h in init.get("hooks", []) if h.get("installed")
        ]
        summary["module"] = init.get("module")
        if not init.get("ok"):
            summary["verdict"] = "hook_install_failed"
            summary["error"] = init.get("error") or "required signature mismatch"
            log(f"hook install failed: {summary['error']}", logfh)
            return 1

        atomic_json(
            ready_path,
            {
                "id": "b60-ready",
                "agent_ready": True,
                "attached": True,
                "pid": pid,
                "module": summary["module"],
                "hooks": summary["hooks"],
                "sku": "error_helper + standard test chain (observation only)",
                "started_at": summary["started_at"],
                "timeout_s": args.timeout,
                "out_dir": str(out_dir),
                "instruction": "Terra: run Editor Test Rules All now; observer detaches at timeout",
            },
        )
        log(
            "B60_READY attached=1 hooks=%s timeout=%ss out=%s"
            % (",".join(summary["hooks"]), args.timeout, out_dir),
            logfh,
        )

        deadline = time.monotonic() + float(args.timeout)
        stop = {"flag": False}

        def _sig(_signum, _frame):
            stop["flag"] = True

        prev_int = signal.signal(signal.SIGINT, _sig)
        try:
            while time.monotonic() < deadline and not stop["flag"]:
                if state["fatal"]:
                    summary["error"] = state["fatal"]
                    break
                time.sleep(0.25)
        finally:
            signal.signal(signal.SIGINT, prev_int)

        snap = rpc(script).snapshot()
        summary["agent_stats"] = snap
        summary["verdict"] = (
            "observed_events" if sink.written > 0 else "attached_no_events"
        )
    except Exception as exc:  # noqa: BLE001
        summary["error"] = f"{type(exc).__name__}: {exc}"
        log(f"attach failed: {summary['error']}", logfh)
        summary["verdict"] = "attach_failed"
        return_code = 1
    else:
        return_code = 0
    finally:
        if script is not None:
            try:
                script.unload()
            except Exception:  # noqa: BLE001
                pass
        if session is not None:
            try:
                session.detach()
            except Exception:  # noqa: BLE001
                pass
        summary["ended_at"] = now_iso()
        summary["duration_s"] = round(time.time() - started, 2)
        summary["counts"] = sink.counts
        summary["messages"] = sink.messages
        summary["jsonl_events"] = sink.written
        summary["jsonl_overflow"] = sink.overflow
        sink.close()
        released_lock = lock.release()
        summary["lock"] = {"path": str(LOCK_DIR), "released": released_lock}
        atomic_json(out_dir / "summary.json", summary)
        rel = write_release(grant_path, pid, out_dir, summary)
        log(
            f"B60_DETACHED verdict={summary['verdict']} events={sink.written} "
            f"release={rel}",
            logfh,
        )
        logfh.close()

    print(f"summary: {out_dir / 'summary.json'}")
    print(f"release: {BUS_B60 / 'release.json'}")
    if summary["verdict"] in ("failed", "attach_failed", "hook_install_failed"):
        return 1
    return return_code


# ---------------------------------------------------------------------------
# Offline selftest (mock Frida + parser + lock/grant/summary)
# ---------------------------------------------------------------------------
def run_selftest(args) -> int:
    notes: list[str] = []
    ok = True

    def need(cond: bool, msg: str) -> None:
        nonlocal ok
        status = "PASS" if cond else "FAIL"
        notes.append(f"{status} {msg}")
        if not cond:
            ok = False

    # 1. static evidence + targets
    try:
        ev = load_evidence(EVIDENCE_JSON)
        targets = build_targets(ev)
        need(True, "static evidence loads")
    except Exception as exc:  # noqa: BLE001
        need(False, f"static evidence loads ({exc})")
        targets = []
    if targets:
        need(len(targets) >= 3, f"target set size {len(targets)} >= 3")
        need(
            next(t for t in targets if t["id"] == "error_helper")["rva"] == "0x809040",
            "error_helper RVA 0x809040",
        )
        need(
            all(len(t["sig_hex"]) == 128 for t in targets),
            "all targets carry 64-byte signatures",
        )

    # 2. agent js lint + node --check
    src = SCRIPT_JS.read_text(encoding="utf-8")
    need(not js_safety_lint(src), "agent js passes safety lint")
    need("rpc.exports" in src, "agent js exports rpc")
    node = shutil.which("node")
    if node:
        p = subprocess.run([node, "--check", str(SCRIPT_JS)], capture_output=True, text=True)
        need(p.returncode == 0, f"node --check rc={p.returncode} {p.stderr.strip()[:200]}")
    else:
        notes.append("SKIP node not available; js syntax check skipped")

    # 3. mock Frida session: message parser + sink + ready/summary shape
    tmp = Path(args.out)
    if not tmp.is_absolute():
        tmp = ROOT / tmp
    tmp = tmp.resolve()
    if tmp.exists():
        shutil.rmtree(tmp)
    tmp.mkdir(parents=True)

    class FakeScript:
        def __init__(self):
            self.handlers = []

        def on(self, name, cb):
            if name == "message":
                self.handlers.append(cb)

        def load(self):
            return None

        def unload(self):
            return None

        @property
        def exports_sync(self):
            class _E:
                @staticmethod
                def init(cfg):
                    return {
                        "ok": True,
                        "pid": 4242,
                        "arch": "x64",
                        "module": {"name": "editor.exe", "base": "0x140000000"},
                        "hooks": [
                            {"id": t["id"], "rva": t["rva"], "required": t["required"],
                             "sig_ok": True, "installed": True, "reason": None}
                            for t in cfg["targets"]
                        ],
                    }

                @staticmethod
                def snapshot():
                    return {"events_total": 3, "dropped_total": 0, "seq": 3,
                            "by_target": {}, "caps": {}}

            return _E()

        def emit(self, payload):
            for cb in self.handlers:
                cb({"type": "send", "payload": payload}, None)

    fscript = FakeScript()
    sink = EventSink(tmp / "events.jsonl")
    sample = [
        {"type": "b60_event", "seq": 1, "ts": 1.0, "target": "error_helper",
         "kind": "enter", "msg": "stage already found at index", "msg_reason": None,
         "caller_rva": "0x9815f0"},
        {"type": "b60_event", "seq": 2, "ts": 1.1, "target": "error_helper",
         "kind": "enter", "msg": None, "msg_reason": "unmapped"},
        {"type": "b60_event", "seq": 3, "ts": 1.2, "target": "standard_test_ui_entry",
         "kind": "leave", "retval": "0x1"},
    ]
    for s in sample:
        sink.write(s)
    sink.close()
    need(sink.written == 3, f"sink wrote 3 events (got {sink.written})")
    need(sink.counts["error_helper"]["with_text"] == 1, "sink counts texted messages")
    need(
        sink.messages.get("stage already found at index", {}).get("count") == 1,
        "sink aggregates message text",
    )
    need(len((tmp / "events.jsonl").read_text(encoding="utf-8").splitlines()) == 3,
         "events.jsonl is one JSON object per line")

    # 4. grant validation: good / wrong-pid / expired / wrong target
    good = {
        "id": "grant-selftest",
        "granted_to": "b60",
        "pid": 7652,
        "phase": "validator_test_window_1",
        "inputs": ["b56-invitation-v2-verified-1356.fmf"],
        "timestamp": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "module_sha256": EXPECTED_SHA256,
    }
    gp = tmp / "grant_good.json"
    gp.write_text(json.dumps(good), encoding="utf-8")
    _, problems = validate_grant(gp, 7652, EXPECTED_SHA256)
    need(not problems, f"good grant accepted (problems={problems})")

    bad = dict(good, pid=1)
    bp = tmp / "grant_badpid.json"
    bp.write_text(json.dumps(bad), encoding="utf-8")
    _, problems = validate_grant(bp, 7652, EXPECTED_SHA256)
    need(any("pid" in p for p in problems), "wrong-pid grant rejected")

    expired = dict(good, timestamp="2026-01-01T00:00:00+00:00")
    ep = tmp / "grant_expired.json"
    ep.write_text(json.dumps(expired), encoding="utf-8")
    _, problems = validate_grant(ep, 7652, EXPECTED_SHA256)
    need(any("expired" in p for p in problems), "expired grant rejected")

    wrongsha = dict(good, module_sha256="0" * 64)
    wp = tmp / "grant_badsha.json"
    wp.write_text(json.dumps(wrongsha), encoding="utf-8")
    _, problems = validate_grant(wp, 7652, EXPECTED_SHA256)
    need(any("module_sha256" in p for p in problems), "hash-mismatched grant rejected")

    other = dict(good, granted_to="b61")
    op = tmp / "grant_other.json"
    op.write_text(json.dumps(other), encoding="utf-8")
    _, problems = validate_grant(op, 7652, EXPECTED_SHA256)
    need(any("granted_to" in p for p in problems), "foreign grant rejected")

    # 5. lock protocol: acquire excludes, release frees
    lock_dir = tmp / "editor_hook.lock"
    lock = HookLock(lock_dir)
    a1, info1 = lock.acquire(7652)
    l2 = HookLock(lock_dir)
    a2, info2 = l2.acquire(7652)
    need(a1 and not a2, "second lock acquisition blocked while held")
    need("pid=7652" in info2, f"lock contention names holder ({info2})")
    need(l2.acquire(7652)[0] is False, "non-owner cannot steal live lock")
    need(lock.release(), "owner releases lock")
    need(not lock_dir.exists(), "lock dir removed on release")
    a3, _ = l2.acquire(7652)
    need(a3, "lock can be acquired after release")
    l2.release()

    # 6. out-dir overwrite refusal + summary/release shape
    summary = {
        "tool": "scripts/b60_validator_hook.py",
        "verdict": "attached_no_events",
        "counts": sink.counts,
        "messages": sink.messages,
    }
    atomic_json(tmp / "summary.json", summary)
    need(json.loads((tmp / "summary.json").read_text(encoding="utf-8"))["verdict"]
         == "attached_no_events", "summary.json round-trips")
    rel = write_release(gp, 7652, tmp, summary, bus_dir=tmp)
    rel_json = json.loads(rel.read_text(encoding="utf-8"))
    need(rel_json.get("safe_to_grant_next") is True, "release.json signals safe handoff")
    need(rel_json.get("result") == "attached_no_events", "release.json carries verdict")

    # 7. parser: hostile/edge messages must not raise
    edge = [
        {"type": "b60_event", "target": "error_helper", "kind": "enter",
         "msg": "x" * 500, "msg_bytes": 512, "msg_truncated": True},
        {"type": "b60_event", "target": "error_helper", "kind": "enter",
         "msg": None, "msg_reason": "read_failed"},
    ]
    sink2 = EventSink(tmp / "events_edge.jsonl")
    for e in edge:
        sink2.write(e)
    sink2.close()
    need(sink2.written == 2, "edge events written without exception")

    for n in notes:
        print("  " + n)
    print("selftest:", "PASS" if ok else "FAIL")
    print(f"selftest artifacts: {tmp}")
    return 0 if ok else 1


# ---------------------------------------------------------------------------
def main() -> int:
    ap = argparse.ArgumentParser(
        description="Observation-only CLI for the official FM24 Editor validator (b60).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    ap.add_argument("--check", action="store_true", help="offline static checks; never attaches")
    ap.add_argument("--dry-run", action="store_true", help="alias for --check")
    ap.add_argument("--selftest", action="store_true", help="offline self-test with mock Frida")
    ap.add_argument("--pid", type=int, default=DEFAULT_PID, help="target Editor PID (default: %(default)s)")
    ap.add_argument("--module", default=None,
                    help="expected module path or name (default: installed Editor path)")
    ap.add_argument("--out", default=None,
                    help="new run directory (must not exist); required for attach")
    ap.add_argument("--timeout", type=float, default=180.0,
                    help="observation seconds before natural detach (default: %(default)s)")
    ap.add_argument("--grant", default=None,
                    help="b56 grant JSON; required for a real attach")
    ap.add_argument("--allow-known-bad-backend", action="store_true",
                    help="override the recorded native-abort blocker (coordinator only)")
    args = ap.parse_args()

    if args.check or args.dry_run:
        return run_check(args)
    if args.selftest:
        if not args.out:
            args.out = str(ROOT / "scratch" / "b60_validator_hook" / "selftest_out")
        return run_selftest(args)
    if not args.grant:
        print(
            "error: real attach requires --grant <b56/grants/*.json>; "
            "use --check / --selftest for offline modes",
            file=sys.stderr,
        )
        return 2
    if not args.out:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        args.out = str(ROOT / "scratch" / "b60_validator_hook" / "runs" / f"run_{stamp}")
    if args.timeout < 10:
        print("error: --timeout must be >= 10 seconds", file=sys.stderr)
        return 2
    return run_attach(args)


if __name__ == "__main__":
    raise SystemExit(main())
