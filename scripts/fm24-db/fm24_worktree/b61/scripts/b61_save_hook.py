#!/usr/bin/env python3
"""b61 — FM24 official Editor save-chain *observation* hook (offline-first CLI).

Scope: the editor-data FMF save chain of the official Pre-Game Editor
(``afe.``/``fmf.`` container + ``cbd.``/``chcd`` payload). The game save ``.fm``
chain is a different format family and is deliberately NOT observed here.

Safety contract (enforced in code, not only documented):
  * Default action is offline. Nothing is attached or spawned unless ``--attach``
    is given AND a fresh b56 grant naming b61 exists AND the module sha256
    matches the pinned baseline AND the shared ``editor_hook.lock`` is taken.
  * Observation only: no argument/return-value/memory/control-flow change and no
    forced success.
  * File IO is logged only for paths under an explicit ``--allow-prefix``
    directory; anything else is counted, never recorded.
  * ``ready.json`` is written only after the agent reports ``agent_ready`` with a
    non-empty hook list for every requested family.
  * Every exit path (including exceptions) detaches, releases the lock, writes a
    summary and a bus ``release.json``.

Exit codes: 0 = success/checks passed, 1 = check failed / no hits / refused,
2 = usage or fatal error.
"""
from __future__ import annotations

import argparse
import contextlib
import datetime as _dt
import hashlib
import io
import json
import os
import platform
import random
import re
import struct
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS_PATH = Path(__file__).resolve().parent / "b61_save_hook.js"
DEFAULT_SOURCE_ROOT = Path(r"<work-root>/fm24")
DEFAULT_BUS = Path(r"<work-root>/fm24/scratch/dispatch_20261117")
OUT_DIR = ROOT / "reports" / "b61_save_hook"
DEFAULT_IO = ROOT / "scratch" / "b61_save_hook" / "io"

PINNED_EDITOR = {
    "sha256": "b82ebe8e032f20171e813c02f53084dc0ac2c43bc8346beb742418efaadadab4",
    "size": 74807296,
    "machine": 0x8664,
    "image_base": 0x140000000,
    "product_hint": "FM24 Pre-Game Editor 24.4.x (editor.exe, PE32+ x64)",
    "evidence_level": "L3 (static PE parse + byte signatures)",
}

# name, RVA, signature hex (mapped bytes at the RVA), kind, arg count
TARGETS = [
    {"name": "afe_member_writer", "rva": 0x408E3B0,
     "sig": "5541565657534883ec70488d6c2470", "kind": "detail", "argCount": 3,
     "role": "per-member 40-byte AES envelope writer (16B key + 16B IV + body)"},
    {"name": "afe_member_reader", "rva": 0x4067A80,
     "sig": "5541565657534881ecd0000000488dac", "kind": "detail", "argCount": 3,
     "role": "envelope reader: u32 key_len, u32 iv_len, 16B key, 16B IV"},
    {"name": "afe_cipher_setup", "rva": 0x4068C00,
     "sig": "554883ec30488d6c243048c745f8feff", "kind": "count", "argCount": 2,
     "role": "AES-128-CTR stream construction from envelope material"},
    {"name": "envelope_random", "rva": 0x15F7F50,
     "sig": "5556574883ec30488d6c243048c745f8", "kind": "count", "argCount": 1,
     "role": "LCG/PCG material generator for the 48-byte envelope state"},
    {"name": "afe_fmf_head_parse", "rva": 0x7C5A20,
     "sig": "554157415641545657534881eca00000", "kind": "count", "argCount": 3,
     "role": "9-byte 'afe.'/'fmf.' header accept + container construction"},
    {"name": "settings_use_fmf_format", "rva": 0x11D700,
     "sig": "4883ec28488d0dd5249a01488d15f0ae", "kind": "count", "argCount": 0,
     "role": "config keys incl. use_fmf_format / save_backup_file / last_save_folder"},
    {"name": "container_dir_enum", "rva": 0x15FF460,
     "sig": "5541574156415541545657534881ec18", "kind": "count", "argCount": 3,
     "role": "container directory enumeration (member names/offsets)"},
]

LOCK_DIR = DEFAULT_BUS / "editor_hook.lock"
STALE_LOCK_S = 120.0
GRANT_MAX_AGE_S = 3600.0        # a grant older than this is not honoured


# ------------------------------------------------------------------- utils ---
def now_iso() -> str:
    return _dt.datetime.now().astimezone().isoformat(timespec="seconds")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def atomic_json(path: Path, obj, overwrite: bool = True) -> bool:
    """Atomic JSON write; refuses to clobber an existing file when asked."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if not overwrite and path.exists():
        return False
    tmp = path.with_name(path.name + f".tmp{os.getpid()}")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)
    return True


def pe_identity(path: Path) -> dict:
    with path.open("rb") as fh:
        head = fh.read(0x1000)
    out: dict = {"path": str(path), "size": path.stat().st_size}
    if head[:2] != b"MZ":
        out["error"] = "not MZ"
        return out
    pe_off = struct.unpack_from("<I", head, 0x3C)[0]
    if head[pe_off:pe_off + 4] != b"PE\0\0":
        out["error"] = "not PE"
        return out
    nsec = struct.unpack_from("<H", head, pe_off + 6)[0]
    opt_size = struct.unpack_from("<H", head, pe_off + 20)[0]
    opt = pe_off + 24
    magic = struct.unpack_from("<H", head, opt)[0]
    out.update({"machine": struct.unpack_from("<H", head, pe_off + 4)[0],
                "sections": nsec, "magic": magic})
    if magic == 0x20B:
        out["image_base"] = struct.unpack_from("<Q", head, opt + 24)[0]
        out["entry_rva"] = struct.unpack_from("<I", head, opt + 16)[0]
    else:
        out["image_base"] = struct.unpack_from("<I", head, opt + 28)[0]
        out["entry_rva"] = struct.unpack_from("<I", head, opt + 16)[0]
    out["subsystem"] = struct.unpack_from("<H", head, opt + 68)[0]
    sections = []
    for i in range(nsec):
        base = opt + opt_size + i * 40
        if base + 40 > len(head):
            break
        sections.append({
            "name": head[base:base + 8].rstrip(b"\0").decode("latin-1"),
            "vsize": struct.unpack_from("<I", head, base + 8)[0],
            "va": struct.unpack_from("<I", head, base + 12)[0],
            "rawsize": struct.unpack_from("<I", head, base + 16)[0],
            "raw": struct.unpack_from("<I", head, base + 20)[0],
            "chars": struct.unpack_from("<I", head, base + 36)[0]})
    out["section_table"] = sections
    return out


def rva_to_file_offset(identity: dict, rva: int):
    for s in identity.get("section_table", []):
        if s["va"] <= rva < s["va"] + max(s["vsize"], s["rawsize"]):
            delta = rva - s["va"]
            if delta >= s["rawsize"]:
                return None, s["name"]
            return s["raw"] + delta, s["name"]
    return None, None


def read_signature(path: Path, identity: dict, rva: int, n: int):
    off, _sec = rva_to_file_offset(identity, rva)
    if off is None:
        return None
    with path.open("rb") as fh:
        fh.seek(off)
        return fh.read(n).hex()


def normalize_prefix(text: str) -> str:
    """Absolute, lowercase, trailing-separator path prefix."""
    p = str(Path(text).resolve()).replace("/", "\\").lower()
    if p and not p.endswith("\\"):
        p += "\\"
    return p


def path_in_prefix(path: str, prefix: str) -> bool:
    p = str(path).replace("/", "\\").lower()
    return p == prefix.rstrip("\\") or p.startswith(prefix)


# --------------------------------------------------------------- shared lock --
class HookLock:
    """Shared editor_hook.lock protocol (atomic mkdir, token-checked release)."""

    def __init__(self, path: Path = LOCK_DIR, hook: str = "b61"):
        self.path = path
        self.hook = hook
        self.token = None
        self.acquired = False

    def _owner_file(self) -> Path:
        return self.path / "owner.json"

    def read_owner(self):
        try:
            return json.loads(self._owner_file().read_text(encoding="utf-8"))
        except Exception:
            return None

    def acquire(self, pid: int, max_wait_s: float = 0.0):
        deadline = time.monotonic() + max_wait_s
        while True:
            try:
                self.path.mkdir(parents=False, exist_ok=False)
                break
            except FileExistsError:
                owner = self.read_owner()
                holder = int(owner.get("observer_pid", -1)) if owner else -1
                age = time.time() - self.path.stat().st_mtime
                stale = age > STALE_LOCK_S and (holder <= 0 or not _pid_alive(holder))
                if stale:
                    moved = self.path.with_name(
                        f"{self.path.name}.stale-{int(time.time())}")
                    try:
                        os.replace(self.path, moved)
                    except OSError as exc:
                        return False, f"stale lock takeover failed: {exc}"
                    continue
                if time.monotonic() >= deadline:
                    return False, (f"editor_hook.lock held by "
                                   f"{(owner or {}).get('hook', 'unknown')} "
                                   f"observer_pid={holder} age={age:.0f}s")
                time.sleep(0.5)
            except OSError as exc:
                return False, f"cannot create lock dir: {exc}"

        self.token = f"b61-{os.getpid()}-{random.getrandbits(48):012x}"
        owner = {"hook": self.hook, "pid": int(pid), "observer_pid": os.getpid(),
                 "token": self.token, "acquired_at": now_iso()}
        try:
            self._owner_file().write_text(json.dumps(owner, indent=1),
                                          encoding="utf-8")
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
        owner = self.read_owner()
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


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        import ctypes
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not handle:
            return False
        try:
            code = ctypes.c_ulong()
            if kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
                return code.value == 259        # STILL_ACTIVE
            return True
        finally:
            kernel32.CloseHandle(handle)
    except Exception:
        return True                              # conservative: assume alive


# ------------------------------------------------------------------- grants --
def _parse_ts(text) -> float | None:
    if not text:
        return None
    try:
        return _dt.datetime.fromisoformat(str(text).replace("Z", "+00:00")).timestamp()
    except Exception:
        return None


def grant_recipients(grant: dict) -> list[str]:
    """Team standard is ``granted_to``; older keys are accepted for robustness."""
    vals = []
    for key in ("granted_to", "to", "grantee", "task"):
        v = grant.get(key)
        if isinstance(v, str):
            vals.extend(p.strip() for p in re.split(r"[,;\s]+", v) if p.strip())
        elif isinstance(v, list):
            vals.extend(str(x).strip() for x in v)
    return vals


def validate_grant(path: Path, pid: int, expect_sha: str) -> tuple[dict | None, list[str]]:
    problems: list[str] = []
    try:
        g = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        return None, [f"grant unreadable: {exc}"]
    if g.get("revoked") or g.get("released") or g.get("cancelled"):
        problems.append("grant marked revoked/released")
    if "b61" not in grant_recipients(g):
        problems.append(f"granted_to={grant_recipients(g)} does not include b61")
    try:
        gpid = int(g.get("pid"))
    except Exception:
        gpid = -1
    if pid and gpid != int(pid):
        problems.append(f"grant pid={gpid} != target pid={pid}")
    ts = _parse_ts(g.get("timestamp")) or _parse_ts(g.get("created_at")) \
        or _parse_ts(g.get("granted_at"))
    if ts is None:
        problems.append("grant has no timestamp/created_at")
    elif time.time() - ts > GRANT_MAX_AGE_S:
        problems.append(f"grant is stale ({int(time.time() - ts)}s old)")
    exp = _parse_ts(g.get("expires_at"))
    if exp is not None and time.time() > exp:
        problems.append("grant expired")
    want_sha = g.get("module_sha256")
    if want_sha and str(want_sha).lower() != str(expect_sha).lower():
        problems.append(f"grant module_sha256={want_sha} != pinned")
    return g, problems


def is_standard_grant_dir(grant_dir: Path, bus: Path) -> bool:
    """True when the grant directory is the team-standard b56/grants location."""
    try:
        standard = (Path(bus) / "b56" / "grants").resolve()
        return Path(grant_dir).resolve() == standard
    except Exception:
        return False


def find_grant(grant_dir: Path, pid: int, pin_sha: str):
    """Best valid b56 grant for b61; returns (path, grant, problems_per_file)."""
    notes = []
    if not grant_dir.is_dir():
        return None, None, [f"grant dir missing: {grant_dir}"]
    best = None
    for path in sorted(grant_dir.glob("*.json")):
        g, problems = validate_grant(path, pid, pin_sha)
        notes.append({"file": str(path), "problems": problems})
        if g is not None and not problems:
            best = (path, g)
            if pid and int(g.get("pid", -1)) == int(pid):
                break
    if best:
        return best[0], best[1], notes
    return None, None, notes


# ---------------------------------------------------------------- JS checks --
def check_js_syntax(js_path: Path) -> tuple[bool, str]:
    node = None
    for cand in ("node", "node.exe"):
        try:
            subprocess.run([cand, "--version"], capture_output=True, check=True)
            node = cand
            break
        except Exception:
            continue
    if not node:
        text = js_path.read_text(encoding="utf-8", errors="replace")
        missing = [t for t in ("rpc.exports", "Interceptor.attach", "send(")
                   if t not in text]
        return (not missing,
                "node unavailable; structural tokens " + (
                    "present" if not missing else f"missing: {missing}"))
    try:
        proc = subprocess.run([node, "--check", str(js_path)],
                              capture_output=True, text=True, timeout=60)
        return proc.returncode == 0, (proc.stderr or "node --check ok").strip()[:400]
    except Exception as exc:
        return False, f"node --check failed to run: {exc}"


def strip_js_comments(text: str) -> str:
    """Remove /* */ and // comments so static checks only see executable code."""
    out = []
    i, n = 0, len(text)
    in_str = None
    while i < n:
        ch = text[i]
        if in_str:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if ch == in_str:
                in_str = None
            i += 1
            continue
        if ch in ("'", '"'):
            in_str = ch
            out.append(ch)
            i += 1
            continue
        if ch == "/" and i + 1 < n and text[i + 1] == "*":
            end = text.find("*/", i + 2)
            i = n if end < 0 else end + 2
            out.append(" ")
            continue
        if ch == "/" and i + 1 < n and text[i + 1] == "/":
            end = text.find(chr(10), i)
            i = n if end < 0 else end
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def check_js_frida17_api(js_path: Path) -> tuple[bool, list[str]]:
    """Static check that the agent uses only Frida 17 export-resolution shapes."""
    text = strip_js_comments(js_path.read_text(encoding="utf-8", errors="replace"))
    problems = []
    if "Process.getModuleByName" not in text:
        problems.append("missing Process.getModuleByName strategy")
    if "getExportByName" not in text:
        problems.append("no getExportByName usage")
    if "findGlobalExportByName" not in text:
        problems.append("missing findGlobalExportByName fallback")
    # the legacy static call must not be the only strategy
    legacy_only = re.findall(r"Module\.(?:getExportByName|findExportByName)\(", text)
    if legacy_only and "Process.getModuleByName" not in text:
        problems.append("legacy static Module export API used exclusively")
    for forbidden in ("retval.replace(", "Memory.write("):
        if forbidden in text:
            problems.append(f"observation-only violation: {forbidden}")
    return not problems, problems


def run_js_mock_harness(out_dir: Path) -> tuple[bool, dict]:
    """Execute the real agent JS against a mock Frida runtime via node."""
    harness = ROOT / "scripts" / "b61_js_mock_test.js"
    if not harness.is_file():
        return False, {"error": "harness missing", "path": str(harness)}
    node = None
    for cand in ("node", "node.exe"):
        try:
            subprocess.run([cand, "--version"], capture_output=True, check=True)
            node = cand
            break
        except Exception:
            continue
    if not node:
        return False, {"error": "node unavailable; JS mock run skipped"}
    json_path = out_dir / "js_mock_test.json"
    try:
        proc = subprocess.run(
            [node, str(harness), str(JS_PATH), "--json", str(json_path)],
            capture_output=True, text=True, timeout=180)
    except Exception as exc:
        return False, {"error": f"harness run failed: {exc}"}
    detail = {"returncode": proc.returncode,
              "json": str(json_path) if json_path.exists() else None,
              "stderr": (proc.stderr or "").strip()[:400]}
    if json_path.exists():
        try:
            data = json.loads(json_path.read_text(encoding="utf-8"))
            detail.update({"cases": data.get("cases"),
                           "checks_ok": data.get("checks_ok"),
                           "failures": data.get("failures")})
        except Exception as exc:
            detail["parse_error"] = str(exc)
    return proc.returncode == 0, detail


# ------------------------------------------------------------------- check ---
def run_check(args) -> int:
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    checks: list[dict] = []
    report: dict = {"generated_at": now_iso(), "checks": checks}

    def add(name, ok, detail, **extra):
        rec = {"name": name, "ok": bool(ok), "detail": detail}
        rec.update(extra)
        checks.append(rec)

    exe = Path(args.editor_exe)
    if not exe.is_file():
        add("editor_exe_present", False, f"missing: {exe}")
        report["editor"] = None
    else:
        ident = pe_identity(exe)
        digest = sha256_file(exe)
        ident["sha256"] = digest
        report["editor"] = ident
        add("editor_exe_present", True, str(exe))
        add("editor_size_pinned", ident.get("size") == PINNED_EDITOR["size"],
            f"{ident.get('size')} vs {PINNED_EDITOR['size']}")
        add("editor_sha256_pinned", digest == PINNED_EDITOR["sha256"], digest)
        add("editor_arch_amd64", ident.get("machine") == PINNED_EDITOR["machine"],
            f"machine=0x{ident.get('machine', 0):04x}")
        add("editor_image_base", ident.get("image_base") == PINNED_EDITOR["image_base"],
            f"image_base={ident.get('image_base')}")
        sigs = []
        for t in TARGETS:
            got = read_signature(exe, ident, t["rva"], len(t["sig"]) // 2)
            ok = got is not None and got.lower() == t["sig"].lower()
            sigs.append({"name": t["name"], "rva": hex(t["rva"]),
                         "va": hex(PINNED_EDITOR["image_base"] + t["rva"]),
                         "expected": t["sig"], "actual": got, "ok": ok,
                         "kind": t["kind"], "role": t["role"]})
        report["targets"] = sigs
        add("all_target_signatures", all(s["ok"] for s in sigs),
            f"{sum(1 for s in sigs if s['ok'])}/{len(sigs)} matched")

    add("agent_script_present", JS_PATH.is_file(), str(JS_PATH))
    if JS_PATH.is_file():
        s_ok, s_detail = check_js_syntax(JS_PATH)
        add("agent_script_syntax", s_ok, s_detail)
        api_ok, api_problems = check_js_frida17_api(JS_PATH)
        add("agent_frida17_api", api_ok, api_problems or "ok")
        report["agent_script"] = {"path": str(JS_PATH),
                                  "bytes": JS_PATH.stat().st_size,
                                  "sha256": sha256_file(JS_PATH)}

    try:
        import frida
        add("frida_importable", True, getattr(frida, "__version__", "unknown"))
        report["frida_version"] = getattr(frida, "__version__", "unknown")
        from frida import core
        has_sync = hasattr(core.Script, "exports_sync")
        has_exports = hasattr(core.Script, "exports")
        add("frida_rpc_facade", has_exports or has_sync,
            f"exports={has_exports} exports_sync={has_sync} "
            f"-> using {'exports' if has_exports else 'exports_sync'}")
        report["frida_rpc"] = {"exports": has_exports, "exports_sync": has_sync}
    except Exception as exc:
        add("frida_importable", False, f"{exc}")

    mock_ok, mock_detail = run_js_mock_harness(out_dir)
    add("js_mock_runtime", mock_ok, json.dumps(mock_detail, ensure_ascii=False))

    # lock state is informational; a held lock blocks attach, not offline use
    lock = HookLock(Path(args.lock_dir))
    owner = lock.read_owner()
    report["lock"] = {"path": str(lock.path),
                      "held": lock.path.exists(), "owner": owner}
    add("lock_free", owner is None,
        f"held by {owner.get('hook')} observer_pid={owner.get('observer_pid')}"
        if owner else "free")

    grant_path, grant, notes = find_grant(Path(args.grant_dir), args.pid,
                                          PINNED_EDITOR["sha256"])
    report["grant"] = {"path": str(grant_path) if grant_path else None,
                       "grant": grant, "candidates": notes,
                       "dir": str(args.grant_dir),
                       "dir_is_standard": is_standard_grant_dir(
                           Path(args.grant_dir), Path(args.bus))}
    add("grant_valid_for_b61", grant is not None,
        json.dumps(grant, ensure_ascii=False)[:400] if grant else
        f"no valid grant for b61/pid={args.pid} in {args.grant_dir}")

    offline = [c for c in checks if c["name"] not in
               ("grant_valid_for_b61", "lock_free")]
    offline_ok = all(c["ok"] for c in offline)
    attach_ready = offline_ok and grant is not None and owner is None
    blockers = []
    if not offline_ok:
        blockers.append("offline checks failed: " +
                        ", ".join(c["name"] for c in offline if not c["ok"]))
    if grant is None:
        blockers.append("no valid b56 grant for b61 (granted_to + pid + timestamp)")
    if owner is not None:
        blockers.append(f"editor_hook.lock held by {owner.get('hook')}")
    report.update({"offline_ok": offline_ok, "attach_ready": attach_ready,
                   "attach_blockers": blockers,
                   "python": {"version": platform.python_version(),
                              "executable": sys.executable,
                              "isolated": bool(sys.flags.isolated)}})
    atomic_json(out_dir / "check.json", report)
    print(json.dumps({"offline_ok": offline_ok, "attach_ready": attach_ready,
                      "attach_blockers": blockers,
                      "out": str(out_dir / "check.json"),
                      "checks": [{"name": c["name"], "ok": c["ok"],
                                  "detail": str(c["detail"])[:120]}
                                 for c in checks]}, ensure_ascii=False, indent=1))
    return 0 if offline_ok else 1


# ---------------------------------------------------------------- dry-run ----
def live_module_path(args) -> str:
    """Absolute path of the module expected in the target process."""
    exe = Path(args.editor_exe)
    try:
        return str(exe.resolve())
    except Exception:
        return str(exe)


def make_options(args) -> dict:
    prefix = normalize_prefix(args.allow_prefix or str(DEFAULT_IO))
    return {
        "pid": int(args.pid or 0),
        "module": args.module,
        "modulePathExpect": live_module_path(args),
        "archExpect": "x64",
        "allowPrefix": prefix,
        "mode": args.mode,
        "maxBytes": int(args.max_bytes),
        "recordCap": int(args.record_cap),
        "observeFileIo": args.mode in ("file", "all"),
        "targets": [{"name": t["name"], "rva": t["rva"], "signature": t["sig"],
                     "kind": t["kind"], "argCount": t["argCount"]} for t in TARGETS],
    }


def build_script_source(options: dict) -> str:
    return "var b61Options = " + json.dumps(options) + ";\n" + \
        JS_PATH.read_text(encoding="utf-8")


def run_dry_run(args) -> int:
    options = make_options(args)
    grant_path, grant, notes = find_grant(Path(args.grant_dir), args.pid,
                                          PINNED_EDITOR["sha256"])
    owner = HookLock(Path(args.lock_dir)).read_owner()
    plan = {
        "mode": "dry-run", "attaches": False, "spawns": False,
        "module": options["module"], "pid": options["pid"],
        "allow_prefix": options["allowPrefix"],
        "observe_file_io": options["observeFileIo"],
        "max_bytes": options["maxBytes"], "record_cap": options["recordCap"],
        "targets": [{"name": t["name"], "rva": hex(t["rva"]),
                     "va": hex(PINNED_EDITOR["image_base"] + t["rva"]),
                     "kind": t["kind"], "role": t["role"]} for t in TARGETS],
        "agent_script": str(JS_PATH),
        "agent_sha256": sha256_file(JS_PATH) if JS_PATH.is_file() else None,
        "script_source_bytes": len(build_script_source(options)),
        "grant": {"path": str(grant_path) if grant_path else None,
                  "valid": grant is not None, "candidates": notes},
        "lock_owner": owner,
        "attach_ready": grant is not None and owner is None,
        "notes": [
            "observation only: no arg/retval/memory modification",
            "file IO logged only under allow_prefix; others counted only",
            "internal hooks require per-RVA byte signature match at attach",
            "ready.json is written only after agent_ready reports non-empty hooks",
        ],
    }
    out = Path(args.out) / "dry_run_plan.json"
    atomic_json(out, plan)
    print(json.dumps({"plan": str(out),
                      **{k: plan[k] for k in ("mode", "attaches", "spawns", "pid",
                                              "allow_prefix", "observe_file_io",
                                              "attach_ready")}},
                     ensure_ascii=False, indent=1))
    return 0


# ----------------------------------------------------------------- attach ----
def rpc_facade(script):
    """Frida 17 exposes the synchronous RPC facade as ``script.exports``."""
    return getattr(script, "exports", None) or getattr(script, "exports_sync", None)


def run_attach(args) -> int:
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    result_path = out_dir / "attach_result.json"
    if result_path.exists() and not args.allow_overwrite_result:
        print(f"REFUSE: {result_path} exists; use a fresh --out or "
              f"--allow-overwrite-result", file=sys.stderr)
        return 1
    if not args.pid:
        print("usage: --attach requires --pid", file=sys.stderr)
        return 2

    exe = Path(args.editor_exe)
    if not exe.is_file():
        print(f"FATAL: editor exe missing: {exe}", file=sys.stderr)
        return 2
    digest = sha256_file(exe)
    if digest != PINNED_EDITOR["sha256"]:
        print(f"REFUSE: editor.exe sha256 {digest} != pinned "
              f"{PINNED_EDITOR['sha256']}", file=sys.stderr)
        return 1

    grant_path, grant, notes = find_grant(Path(args.grant_dir), args.pid, digest)
    if grant is None:
        print("REFUSE: no valid b56 grant for b61/" + str(args.pid), file=sys.stderr)
        print(json.dumps(notes, ensure_ascii=False, indent=1), file=sys.stderr)
        return 1

    lock = HookLock(Path(args.lock_dir))
    ok, token = lock.acquire(args.pid, max_wait_s=float(args.lock_wait))
    if not ok:
        print(f"REFUSE: {token}", file=sys.stderr)
        return 1

    options = make_options(args)
    source = build_script_source(options)
    io_dir = Path(args.allow_prefix or str(DEFAULT_IO))
    io_dir.mkdir(parents=True, exist_ok=True)

    jsonl_path = out_dir / f"hook_{time.strftime('%Y%m%d-%H%M%S')}_{args.pid}.jsonl"
    ready_path = out_dir / "ready.json"
    summary: dict = {
        "task": "b61", "attached": False, "ready": False,
        "pid": int(args.pid), "grant": str(grant_path),
        "module_sha256": digest, "allow_prefix": options["allowPrefix"],
        "grant_dir": str(args.grant_dir),
        "grant_dir_is_standard": is_standard_grant_dir(Path(args.grant_dir),
                                                       Path(args.bus)),
        "mode": options["mode"], "started_at": now_iso(),
        "limits": {"record_cap": options["recordCap"],
                   "max_bytes": options["maxBytes"],
                   "timeout_s": args.timeout,
                   "observation_only": True, "no_spawn": True},
        "verdict": "failed", "errors": [],
    }
    fh = None
    session = None
    script = None
    detach_state = {"attempted": False, "ok": False, "error": None}
    unload_state = {"attempted": False, "ok": False, "error": None}
    started = time.time()
    return_code = 1
    try:
        import frida
        session = frida.attach(int(args.pid))
        summary["attached"] = True
        script = session.create_script(source, name="b61_save_hook")
        agent_ready: dict = {}
        fatal: list[str] = []

        def on_message(message, _data):
            if message.get("type") == "error":
                fatal.append(str(message.get("description"))[:400])
                return
            payload = message.get("payload") or {}
            payload["_host_ts"] = round(time.time() - started, 3)
            if payload.get("kind") == "agent_ready":
                agent_ready.update(payload)
            if fh is not None:
                fh.write(json.dumps(payload, ensure_ascii=False) + "\n")
                fh.flush()

        fh = jsonl_path.open("w", encoding="utf-8")
        script.on("message", on_message)
        script.load()
        facade = rpc_facade(script)
        if facade is None:
            raise RuntimeError("no RPC facade on script (frida API mismatch)")
        init = facade.init(options)
        summary["agent_init"] = init
        summary["signature_check"] = init.get("guard", [])
        summary["module_identity"] = init.get("moduleIdentity")
        files = init.get("fileHooks") or []
        funcs = init.get("funcHooks") or []

        want_files = options["mode"] in ("file", "all")
        want_funcs = options["mode"] in ("funcs", "all")
        if not init.get("ok"):
            summary["verdict"] = "hook_install_failed"
            summary["errors"].append(init.get("error") or "agent refused to init")
            return_code = 1
        elif (want_files and not files) or (want_funcs and not funcs):
            summary["verdict"] = "hook_install_empty"
            summary["errors"].append(
                f"fileHooks={files} funcHooks={funcs} (expected non-empty)")
            return_code = 1
        else:
            summary["ready"] = True
            summary["verdict"] = "ready_no_events"
            wrote = atomic_json(ready_path, {
                "id": "b61-ready", "agent_ready": True, "attached": True,
                "pid": int(args.pid), "fileHooks": files, "funcHooks": funcs,
                "strategies": init.get("strategies"), "mode": options["mode"],
                "allow_prefix": options["allowPrefix"],
                "started_at": summary["started_at"], "timeout_s": args.timeout,
                "out_dir": str(out_dir),
                "instruction": ("Terra: perform the Save As to a NEW file under "
                                "allow_prefix now; observer detaches at timeout"),
            }, overwrite=False)
            summary["ready_file_written"] = wrote
            print(json.dumps({"attached": True, "ready": True, "pid": int(args.pid),
                              "fileHooks": files, "funcHooks": funcs,
                              "jsonl": str(jsonl_path), "ready": str(ready_path),
                              "timeout_s": args.timeout}, ensure_ascii=False))
            deadline = time.monotonic() + float(args.timeout)
            while time.monotonic() < deadline:
                if fatal:
                    summary["errors"].extend(fatal)
                    break
                time.sleep(0.5)

        try:
            summary["agent_summary"] = facade.summarize()
        except Exception as exc:
            summary["errors"].append(f"summarize failed: {exc}")
    except Exception as exc:
        summary["errors"].append(f"{type(exc).__name__}: {exc}")
        summary["verdict"] = "attach_failed"
        return_code = 2
    finally:
        # always: unload, detach, close log, release lock, write summary/release
        if script is not None:
            unload_state["attempted"] = True
            try:
                script.unload()
                unload_state["ok"] = True
            except Exception as exc:
                unload_state["error"] = str(exc)
        if session is not None:
            detach_state["attempted"] = True
            try:
                session.detach()
                detach_state["ok"] = True
            except Exception as exc:
                detach_state["error"] = str(exc)
        if fh is not None:
            fh.close()
        summary["detached"] = detach_state["ok"]
        summary["detach"] = detach_state
        summary["unload"] = unload_state
        if detach_state["attempted"] and not detach_state["ok"]:
            summary["errors"].append(
                f"detach failed: {detach_state['error']}")
        summary["lock"] = {"path": str(lock.path), "token": token,
                           "released": lock.release()}
        summary["ended_at"] = now_iso()
        summary["duration_s"] = round(time.time() - started, 2)
        if jsonl_path.exists():
            summary["jsonl"] = str(jsonl_path)
            summary["jsonl_sha256"] = sha256_file(jsonl_path)
        hits = ((summary.get("agent_summary") or {}).get("hits")
                or (agent_ready_hits(jsonl_path) if jsonl_path.exists() else {}))
        summary["hits"] = hits
        if summary.get("ready"):
            summary["verdict"] = "saved_chain_observed" if hits else "ready_no_events"
            return_code = 0 if hits else 1
        atomic_json(result_path, summary, overwrite=True)
        write_bus_release(args, summary)

    print(json.dumps({k: summary.get(k) for k in
                      ("attached", "ready", "verdict", "hits", "jsonl",
                       "duration_s", "errors", "lock")},
                     ensure_ascii=False, indent=1))
    print(f"result: {result_path}")
    return return_code


def agent_ready_hits(jsonl_path: Path) -> dict:
    hits: dict[str, int] = {}
    try:
        with jsonl_path.open("r", encoding="utf-8", errors="replace") as fh:
            for line in fh:
                try:
                    rec = json.loads(line)
                except Exception:
                    continue
                if rec.get("kind") == "func":
                    hits[rec.get("target", "?")] = hits.get(rec.get("target", "?"), 0) + 1
    except OSError:
        pass
    return hits


def write_bus_release(args, summary: dict) -> None:
    bus = Path(args.bus) / "b61"
    if not bus.is_dir():
        return
    atomic_json(bus / "release.json", {
        "id": "b61-release", "task": "b61", "released": True,
        "at": now_iso(), "pid": summary.get("pid"),
        "verdict": summary.get("verdict"), "ready": summary.get("ready"),
        "hits": summary.get("hits"),
        "jsonl": summary.get("jsonl"),
        "lock_released": (summary.get("lock") or {}).get("released"),
    })


class _MockScript:
    def __init__(self, init_result, summary_result=None, raise_on_init=False):
        self.handlers = []
        self.loaded = False
        self.unloaded = False
        self.exports = _MockExports(init_result, summary_result, raise_on_init)

    def on(self, event, cb):
        self.handlers.append((event, cb))

    def load(self):
        self.loaded = True

    def unload(self):
        self.unloaded = True


class _MockExports:
    def __init__(self, init_result, summary_result, raise_on_init):
        self.init_result = init_result
        self.summary_result = summary_result or {"hits": {}}
        self.raise_on_init = raise_on_init
        self.init_calls = 0

    def init(self, cfg):
        self.init_calls += 1
        if self.raise_on_init:
            raise RuntimeError("mock init exploded")
        return self.init_result

    def summarize(self):
        return self.summary_result


class _MockSession:
    def __init__(self, script, fail_detach=False):
        self.script = script
        self.detached = False
        self.fail_detach = fail_detach

    def create_script(self, source, name=None):
        self.source = source
        return self.script

    def detach(self):
        if self.fail_detach:
            raise RuntimeError("mock detach failure")
        self.detached = True


class _MockFrida:
    """Minimal stand-in for the frida module, used only in --selftest."""

    def __init__(self, init_result, summary_result=None, raise_on_init=False,
                 fail_detach=False):
        self.script = _MockScript(init_result, summary_result, raise_on_init)
        self.session = _MockSession(self.script, fail_detach)
        self.attached_pids = []

    def attach(self, pid):
        self.attached_pids.append(pid)
        return self.session


def _with_mock_frida(mock, fn, quiet: bool = False):
    """Temporarily replace sys.modules['frida'] with a mock for one call."""
    saved = sys.modules.get("frida")
    sys.modules["frida"] = mock
    sink = io.StringIO() if quiet else None
    try:
        if sink is None:
            return fn()
        with contextlib.redirect_stdout(sink):
            return fn()
    finally:
        if saved is None:
            sys.modules.pop("frida", None)
        else:
            sys.modules["frida"] = saved


# --------------------------------------------------------------- selftest ----
def run_selftest(args) -> int:
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    checks: list[dict] = []

    def add(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": str(detail)[:400]})

    tmp_root = ROOT / "scratch" / "b61_save_hook" / "selftest"
    if tmp_root.exists():
        for p in sorted(tmp_root.rglob("*"), reverse=True):
            if p.is_file():
                p.unlink()
            elif p.is_dir():
                for junk in p.glob("*"):
                    pass
                try:
                    p.rmdir()
                except OSError:
                    pass
    tmp_root.mkdir(parents=True, exist_ok=True)

    # 1. identity + signatures + negative guard
    exe = Path(args.editor_exe)
    ident = pe_identity(exe) if exe.is_file() else {"error": "missing"}
    add("exe_readable", "error" not in ident, exe)
    if "error" not in ident:
        add("exe_sha256_pinned", sha256_file(exe) == PINNED_EDITOR["sha256"], exe)
        matched = sum(1 for t in TARGETS
                      if (read_signature(exe, ident, t["rva"], len(t["sig"]) // 2)
                          or "").lower() == t["sig"].lower())
        add("all_signatures", matched == len(TARGETS), f"{matched}/{len(TARGETS)}")
        broken = dict(TARGETS[0])
        broken["sig"] = "00" + broken["sig"][2:]
        got = read_signature(exe, ident, broken["rva"], len(broken["sig"]) // 2)
        add("guard_detects_mismatch", got is not None and
            got.lower() != broken["sig"].lower(), f"{got} vs {broken['sig']}")

    # 2. agent script invariants
    if JS_PATH.is_file():
        ok, detail = check_js_syntax(JS_PATH)
        add("script_syntax", ok, detail)
        api_ok, problems = check_js_frida17_api(JS_PATH)
        add("script_frida17_api", api_ok, problems or "ok")
        text = strip_js_comments(JS_PATH.read_text(encoding="utf-8"))
        add("script_no_memory_write",
            "Memory.write(" not in text and "retval.replace(" not in text,
            "observation-only invariant")
        add("script_prefix_separator", "p += '\\\\'" in text or "charAt(p.length - 1)"
            in text, "trailing separator enforced")
        add("script_nul_bounded",
            "code === 0" in text and "hitNul = true" in text,
            "wide-string read bounded by first NUL")
        add("script_ready_needs_hooks", "wantFiles" in text and "wantFuncs" in text,
            "ready requires non-empty hook families")
    else:
        add("script_present", False, JS_PATH)

    # 3. Frida 17 API shape (mock, no attach)
    rpc_name, rpc_detail = probe_frida_api()
    add("frida_rpc_api", rpc_name is not None, rpc_detail)

    # 4. export-resolution shape mock: emulate the JS strategy ladder in Python
    add("export_ladder_order", *_ladder_check())

    # 4b. real JS agent executed against a mock Frida runtime (no attach)
    mock_ok, mock_detail = run_js_mock_harness(out_dir)
    add("js_mock_runtime", mock_ok, json.dumps(mock_detail, ensure_ascii=False))

    # 5. path prefix guard semantics
    pref = normalize_prefix("<work-root>/x/io")
    add("prefix_has_separator", pref.endswith("\\"), pref)
    add("prefix_sibling_rejected",
        not path_in_prefix("<work-root>\\x\\io2\\a.fmf", pref),
        "io2 must not match io")
    add("prefix_child_accepted",
        path_in_prefix("<work-root>\\x\\io\\a.fmf", pref), "child accepted")

    # 6. lock protocol incl. contention
    lock_dir = tmp_root / "lock"
    a = HookLock(lock_dir)
    b = HookLock(lock_dir)
    ok_a, token_a = a.acquire(4242, max_wait_s=0)
    add("lock_acquire", ok_a, token_a)
    ok_b, why_b = b.acquire(4242, max_wait_s=0)
    add("lock_contention_refused", not ok_b, why_b)
    owner = a.read_owner()
    add("lock_owner_fields",
        all(k in (owner or {}) for k in ("hook", "pid", "observer_pid", "token",
                                        "acquired_at")), owner)
    # release with wrong token must not remove someone else's lock
    thief = HookLock(lock_dir)
    thief.acquired = True
    thief.token = "not-the-token"
    add("lock_wrong_token_refused", thief.release() is False, "no deletion")
    add("lock_release", a.release() is True, "own lock released")
    add("lock_gone", not lock_dir.exists(), lock_dir)

    # 7. grant validation matrix
    good = {"id": "t", "granted_to": "b61", "pid": 7652,
            "phase": "save_window", "inputs": ["x.xml"],
            "timestamp": _dt.datetime.now().astimezone().isoformat(timespec="seconds"),
            "module_sha256": PINNED_EDITOR["sha256"]}
    gp = tmp_root / "grant_good.json"
    gp.write_text(json.dumps(good), encoding="utf-8")
    _g, problems = validate_grant(gp, 7652, PINNED_EDITOR["sha256"])
    add("grant_good", not problems, problems)

    wrong_to = dict(good, granted_to="b60")
    wp = tmp_root / "grant_wrong_to.json"
    wp.write_text(json.dumps(wrong_to), encoding="utf-8")
    _g, problems = validate_grant(wp, 7652, PINNED_EDITOR["sha256"])
    add("grant_wrong_recipient_rejected", bool(problems), problems)

    wrong_pid = dict(good, pid=1)
    pp = tmp_root / "grant_wrong_pid.json"
    pp.write_text(json.dumps(wrong_pid), encoding="utf-8")
    _g, problems = validate_grant(pp, 7652, PINNED_EDITOR["sha256"])
    add("grant_wrong_pid_rejected", bool(problems), problems)

    old = dict(good, timestamp="2020-01-01T00:00:00+08:00")
    op = tmp_root / "grant_old.json"
    op.write_text(json.dumps(old), encoding="utf-8")
    _g, problems = validate_grant(op, 7652, PINNED_EDITOR["sha256"])
    add("grant_stale_rejected", bool(problems), problems)

    revoked = dict(good, revoked=True)
    rp = tmp_root / "grant_revoked.json"
    rp.write_text(json.dumps(revoked), encoding="utf-8")
    _g, problems = validate_grant(rp, 7652, PINNED_EDITOR["sha256"])
    add("grant_revoked_rejected", bool(problems), problems)

    gdir = tmp_root / "grants"
    gdir.mkdir(exist_ok=True)
    (gdir / "a.json").write_text(json.dumps(good), encoding="utf-8")
    found, grant, _notes = find_grant(gdir, 7652, PINNED_EDITOR["sha256"])
    add("find_grant_picks_valid", found is not None and grant is not None, found)

    # 8. ready gate: empty hooks must not be reported ready
    add("ready_gate_blocks_empty", _ready_gate_blocks(),
        "(mode=all, no hooks) -> not ready")

    # 9. refuse to clobber an existing attach_result.json
    res_path = tmp_root / "ob" / "attach_result.json"
    res_path.parent.mkdir(parents=True, exist_ok=True)
    res_path.write_text('{"old":true}', encoding="utf-8")
    add("result_not_overwritten", atomic_json(res_path, {"new": True},
                                              overwrite=False) is False,
        "existing file kept")

    # 10. log parser
    sample = out_dir / "selftest_sample.jsonl"
    rows = [
        {"kind": "agent_start", "module": "editor.exe"},
        {"kind": "file_open", "path": "d:\\io\\a.fmf"},
        {"kind": "file_write", "path": "d:\\io\\a.fmf", "length": 1024,
         "head": "0201"},
        {"kind": "func", "target": "afe_member_writer", "phase": "enter"},
        {"kind": "func", "target": "afe_member_writer", "phase": "leave"},
        {"kind": "summary", "hits": {"afe_member_writer": 2}, "records": 6},
    ]
    sample.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
    parsed = parse_log(sample)
    add("log_parser_records", parsed["records"] == len(rows), parsed["records"])
    add("log_parser_hits", parsed["hits"].get("afe_member_writer") == 2,
        parsed["hits"])
    add("log_parser_writes", len(parsed["writes"]) == 1, len(parsed["writes"]))
    add("log_parser_summary",
        (parsed["summary"] or {}).get("hits", {}).get("afe_member_writer") == 2,
        parsed["summary"])

    # 11. attach path with a mock frida module: ready gate, finally-release,
    #     result-not-overwritten, and refusal paths (no real process involved)
    at = tmp_root / "attach"
    at.mkdir(parents=True, exist_ok=True)
    gdir2 = at / "grants"
    gdir2.mkdir(exist_ok=True)
    (gdir2 / "b61.json").write_text(json.dumps(good), encoding="utf-8")
    bus_dir = at / "bus"
    (bus_dir / "b61").mkdir(parents=True, exist_ok=True)
    lock_dir2 = at / "lock"

    def attach_args(out_name, extra_argv):
        argv = ["b61_save_hook.py", "--attach", "--pid", "7652",
                "--editor-exe", str(exe), "--grant-dir", str(gdir2),
                "--lock-dir", str(lock_dir2), "--bus", str(bus_dir),
                "--allow-prefix", str(at / "io"), "--timeout", "0.2",
                "--out", str(at / out_name)] + extra_argv
        return _parse_args_for_test(argv)

    def run_attach_case(out_name, init_result, summary_result=None,
                        raise_on_init=False, extra_argv=None):
        mock = _MockFrida(init_result, summary_result, raise_on_init)
        args2 = attach_args(out_name, extra_argv or [])
        code = _with_mock_frida(mock, lambda: run_attach(args2), quiet=True)
        return code, mock, args2

    ok_init = {"ok": True, "fileHooks": ["CreateFileW", "WriteFile"],
               "funcHooks": ["afe_member_writer"],
               "guard": [{"name": "afe_member_writer", "ok": True}],
               "strategies": {"CreateFileW": "Process.getModuleByName().getExportByName"},
               "moduleIdentity": {"ok": True, "arch": "x64", "problems": []},
               "errors": []}

    code, mock, args2 = run_attach_case("ok_case", ok_init,
                                       {"hits": {"afe_member_writer": 2}})
    add("attach_ready_success", code == 0, f"exit={code}")
    add("attach_ready_file_written",
        (at / "ok_case" / "ready.json").exists(), "ready.json exists")
    add("attach_result_written",
        (at / "ok_case" / "attach_result.json").exists(), "attach_result.json")
    add("attach_script_unloaded", mock.script.unloaded is True, "")
    add("attach_session_detached", mock.session.detached is True, "")
    add("attach_lock_released", not lock_dir2.exists(), str(lock_dir2))
    add("attach_bus_release_written", (bus_dir / "b61" / "release.json").exists(),
        "release.json")
    res = json.loads((at / "ok_case" / "attach_result.json").read_text(
        encoding="utf-8"))
    add("attach_hits_recorded", res.get("hits", {}).get("afe_member_writer") == 2,
        res.get("hits"))
    add("attach_verdict_observed", res.get("verdict") == "saved_chain_observed",
        res.get("verdict"))
    # detach must be reported from the real call result, not inferred from a var
    add("attach_detached_field_true", res.get("detached") is True,
        str(res.get("detached")))
    add("attach_detach_state_recorded",
        (res.get("detach") or {}).get("attempted") is True and
        (res.get("detach") or {}).get("ok") is True, res.get("detach"))
    add("attach_unload_state_recorded",
        (res.get("unload") or {}).get("ok") is True, res.get("unload"))
    add("attach_module_identity_recorded",
        (res.get("module_identity") or {}).get("ok") is True,
        res.get("module_identity"))

    # empty hook families must NOT be reported ready and must still release
    empty_init = {"ok": False, "fileHooks": [], "funcHooks": [],
                  "guard": [], "errors": ["no export resolved"]}
    code, mock, _a = run_attach_case("empty_case", empty_init)
    add("attach_empty_hooks_refused", code == 1, f"exit={code}")
    add("attach_empty_no_ready_file",
        not (at / "empty_case" / "ready.json").exists(), "no ready.json")
    add("attach_empty_still_released", mock.session.detached is True and
        not lock_dir2.exists(), "detached + lock released")
    res2 = json.loads((at / "empty_case" / "attach_result.json").read_text(
        encoding="utf-8"))
    add("attach_empty_verdict",
        res2.get("verdict") in ("hook_install_failed", "hook_install_empty"),
        res2.get("verdict"))

    # module identity mismatch must refuse readiness (host cannot prove it by hashing)
    id_bad = dict(ok_init)
    id_bad["ok"] = False
    id_bad["moduleIdentity"] = {"ok": False, "arch": "x64",
                                "path": "z:\\other\\editor.exe",
                                "expectedPath": "z:\\expected\\editor.exe",
                                "problems": ["module path mismatch"]}
    id_bad["fileHooks"] = []
    id_bad["funcHooks"] = []
    code, mock, _a = run_attach_case("identity_case", id_bad)
    add("attach_identity_mismatch_refused", code == 1 and not
        (at / "identity_case" / "ready.json").exists(),
        f"exit={code} ready={ (at / 'identity_case' / 'ready.json').exists() }")

    # an exception inside init must still detach, release and record failure
    code, mock, _a = run_attach_case("boom_case", ok_init, raise_on_init=True)
    add("attach_exception_releases", mock.session.detached is True and
        not lock_dir2.exists(), "detached + lock released")
    res3 = json.loads((at / "boom_case" / "attach_result.json").read_text(
        encoding="utf-8"))
    add("attach_exception_recorded",
        res3.get("verdict") == "attach_failed" and res3.get("errors"),
        res3.get("errors"))
    add("attach_exception_exit", code == 2, f"exit={code}")

    # a failing detach must be recorded as such, never claimed as success
    det_mock = _MockFrida(ok_init, {"hits": {"afe_member_writer": 1}},
                          fail_detach=True)
    det_args = attach_args("detach_fail_case", [])
    _with_mock_frida(det_mock, lambda: run_attach(det_args), quiet=True)
    det_res = json.loads((at / "detach_fail_case" / "attach_result.json")
                         .read_text(encoding="utf-8"))
    add("attach_detach_failure_recorded",
        det_res.get("detached") is False and
        (det_res.get("detach") or {}).get("ok") is False and
        any("detach failed" in e for e in (det_res.get("errors") or [])),
        det_res.get("detach"))

    # an existing attach_result.json must not be silently replaced
    (at / "dup_case").mkdir(parents=True, exist_ok=True)
    (at / "dup_case" / "attach_result.json").write_text('{"keep":true}',
                                                        encoding="utf-8")
    code, mock, _a = run_attach_case("dup_case", ok_init)
    kept = json.loads((at / "dup_case" / "attach_result.json").read_text(
        encoding="utf-8"))
    add("attach_refuses_overwrite", code == 1 and kept.get("keep") is True,
        f"exit={code} content={kept}")

    report = {"generated_at": now_iso(),
              "ok": all(c["ok"] for c in checks), "checks": checks}
    atomic_json(out_dir / "selftest.json", report)
    print(json.dumps({"ok": report["ok"], "out": str(out_dir / "selftest.json"),
                      "failed": [c for c in checks if not c["ok"]]},
                     ensure_ascii=False, indent=1))
    return 0 if report["ok"] else 1


def probe_frida_api():
    """Report which RPC facade this Frida build exposes (no attach)."""
    try:
        import frida
        from frida import core
    except Exception as exc:
        return None, f"frida unavailable: {exc}"
    has_exports = hasattr(core.Script, "exports")
    has_sync = hasattr(core.Script, "exports_sync")
    if has_exports:
        return "exports", f"frida {getattr(frida, '__version__', '?')}: script.exports"
    if has_sync:
        return "exports_sync", f"frida {getattr(frida, '__version__', '?')}: exports_sync"
    return None, "no rpc facade on frida.core.Script"


def _ladder_check():
    """The JS must try Process.getModuleByName before legacy static Module APIs."""
    text = strip_js_comments(JS_PATH.read_text(encoding="utf-8"))
    order = []
    for token in ("Process.getModuleByName().getExportByName",
                  "Module.findGlobalExportByName",
                  "Module.getExportByName(legacy)",
                  "Module.findExportByName(legacy)"):
        order.append(text.find(token))
    present = [i for i in order if i >= 0]
    ok = len(present) >= 2 and order[0] >= 0 and order[0] == min(present)
    return ok, f"positions={order}"


def _ready_gate_blocks():
    """Mirror of the JS ready gate: empty hook families must not be 'ready'."""
    text = strip_js_comments(JS_PATH.read_text(encoding="utf-8"))
    return ("const ok = (!wantFiles || files.length > 0) && "
            "(!wantFuncs || funcs.length > 0);") in text


# ------------------------------------------------------------ log parsing ----
def parse_log(path: Path) -> dict:
    counts: dict[str, int] = {}
    hits: dict[str, int] = {}
    writes: list[dict] = []
    opens: list[str] = []
    errors: list[str] = []
    guard: list[dict] = []
    summary: dict = {}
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
            kind = rec.get("kind", "?")
            counts[kind] = counts.get(kind, 0) + 1
            if kind == "func":
                t = rec.get("target", "?")
                hits[t] = hits.get(t, 0) + 1
            elif kind == "file_write" and len(writes) < 500:
                r = dict(rec)
                r.pop("head", None)
                writes.append(r)
            elif kind == "file_open" and len(opens) < 500:
                opens.append(rec.get("path", ""))
            elif kind in ("host_error", "agent_error"):
                errors.append(str(rec.get("detail"))[:200])
            elif kind == "agent_ready":
                guard = rec.get("guard") or []
            elif kind == "summary":
                summary = rec
    return {"records": records, "counts": counts, "hits": hits, "writes": writes,
            "opens": opens, "errors": errors, "guard": guard, "summary": summary}


def run_summary(args) -> int:
    path = Path(args.summary_log)
    if not path.is_file():
        print(f"FATAL: no log at {path}", file=sys.stderr)
        return 2
    parsed = parse_log(path)
    out = Path(args.out) / "log_summary.json"
    atomic_json(out, parsed)
    print(json.dumps({k: parsed[k] for k in ("records", "counts", "hits", "errors")},
                     ensure_ascii=False, indent=1))
    print(f"summary -> {out}")
    return 0 if parsed["records"] else 1


# -------------------------------------------------------------------- main ---
def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="b61_save_hook.py",
        description="FM24 official Editor save-chain observation hook (offline-first).",
        formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument("--check", action="store_true",
                    help="offline identity/signature/grant/lock check -> check.json")
    ap.add_argument("--dry-run", action="store_true",
                    help="print the attach plan; never attaches or spawns")
    ap.add_argument("--selftest", action="store_true",
                    help="offline self-test (identity, signatures, API shape, lock, "
                         "grant matrix, path guard, log parser)")
    ap.add_argument("--attach", action="store_true",
                    help="attach to a running editor (needs grant + pin + lock)")
    ap.add_argument("--summary-log", metavar="JSONL",
                    help="parse a hook JSONL into log_summary.json")
    ap.add_argument("--pid", type=int, default=0, help="target process id")
    ap.add_argument("--module", default="editor.exe", help="target module name")
    ap.add_argument("--mode", choices=["file", "funcs", "all"], default="all",
                    help="observation families to install")
    ap.add_argument("--allow-prefix", metavar="DIR",
                    help="only file IO under this directory is logged")
    ap.add_argument("--max-bytes", type=int, default=64,
                    help="max bytes sampled per buffer")
    ap.add_argument("--record-cap", type=int, default=20000,
                    help="max emitted records before dropping")
    ap.add_argument("--timeout", type=float, default=180.0,
                    help="seconds to observe after ready")
    ap.add_argument("--lock-wait", type=float, default=0.0,
                    help="seconds to wait for editor_hook.lock")
    ap.add_argument("--allow-overwrite-result", action="store_true",
                    help="allow replacing an existing attach_result.json")
    ap.add_argument("--source-root", default=str(DEFAULT_SOURCE_ROOT),
                    help="read-only source root containing input/editor.exe")
    ap.add_argument("--editor-exe", default=None,
                    help="explicit editor.exe path (default <source-root>/input/editor.exe)")
    ap.add_argument("--out", default=str(OUT_DIR), help="output directory")
    ap.add_argument("--bus", default=str(DEFAULT_BUS), help="dispatch bus root")
    ap.add_argument("--grant-dir", default=None,
                    help="grant directory (default <bus>/b56/grants)")
    ap.add_argument("--lock-dir", default=str(LOCK_DIR),
                    help="shared editor_hook.lock directory")
    return ap


def _parse_args_for_test(argv) -> argparse.Namespace:
    # argv[0] is the program name by convention; argparse parses the rest.
    return build_parser().parse_args(list(argv)[1:])


def main() -> int:
    ap = build_parser()
    args = ap.parse_args()

    if args.editor_exe is None:
        args.editor_exe = str(Path(args.source_root) / "input" / "editor.exe")
    if args.grant_dir is None:
        args.grant_dir = str(Path(args.bus) / "b56" / "grants")

    if args.summary_log:
        return run_summary(args)
    if args.check:
        return run_check(args)
    if args.selftest:
        return run_selftest(args)
    if args.dry_run:
        return run_dry_run(args)
    if args.attach:
        return run_attach(args)
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
