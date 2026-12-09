"""W3-02/EXT-4 static preflight and single-process Frida capture for editor.exe.

Modes
-----
--selftest : verify on-disk PE anchors, hashes and manifest only (never starts the editor)
--run      : start one write-isolated editor.exe inside a kill-on-close job, attach Frida,
             capture file opens (with optional in-process redirection), loader windows,
             factory census, diagnostics and the final window/exit state.

Every launch is cleaned up in a ``finally`` block; ``<game-root>`` is only ever opened read-only.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import fm27_config as cfg

TASK = cfg.SCRATCH_DIR / "w3_02_frida_l4"
OUT = TASK / "out"
MUTATED = TASK / "mutated_db"
BASE = 0x140000000
SENTINEL = "FM27_L4_VERIFIED_CLUB"

ANCHORS = {
    "error_string_constructor": 0x1405F0670,
    "process_command_line": 0x1401DCA30,
    "load_default_database": 0x1401DB990,
    "load_database": 0x1401DBC80,
    "row_factory": 0x1406FCAB0,
    "slot17_callsite": 0x1406E5374,
}
CLUB_VTABLE = 0x141D09CF8
CLUB_ROWS = 100_432

# ---------------------------------------------------------------- JS agent
JS = r"""
const opt = OPTIONS;
const mod = Process.getModuleByName('editor.exe');
const va = r => mod.base.add(r);
const state = {
  file_opens: [], redirected: [], reads: 0, bytes_read: 0,
  loads: [], census: Object.create(null), factory_calls: 0,
  diagnostics: [], diagnostic_total: 0, string_calls: 0, slot17: [], errors: []
};

function emit(kind, extra) { send(Object.assign({kind, t: Date.now()}, extra)); }
function norm(p) { return p.replace(/^\\\\\?\\/, '').replace(/\//g, '\\').toLowerCase(); }

// ---- in-process read-only redirection -------------------------------
const redirects = Object.create(null);
for (const [from, to] of opt.redirects) redirects[norm(from)] = to;
const handles = new Set();
const GetFileSizeEx = new NativeFunction(
  Module.getExportByName('kernel32.dll', 'GetFileSizeEx'), 'int', ['pointer', 'pointer']);

function fileSize(h) {
  try { const b = Memory.alloc(8); return GetFileSizeEx(h, b) ? b.readU64().toString() : null; }
  catch (e) { return null; }
}

for (const name of ['kernelbase.dll', 'kernel32.dll']) {
  const addr = Module.findExportByName(name, 'CreateFileW');
  if (addr === null) continue;
  Interceptor.attach(addr, {
    onEnter(args) {
      if (args[0].isNull()) return;
      let path; try { path = args[0].readUtf16String(); } catch (e) { return; }
      if (!/\.dat$/i.test(path)) return;
      const access = args[1].toUInt32(), disposition = args[4].toUInt32();
      const key = norm(path);
      const abs = /^(?:[a-z]:|\\)/.test(key) ? key : norm(opt.cwd) + '\\' + key;
      const readOnly = (access & ~0x801200a9) === 0 && disposition === 3 &&
                       (args[5].toUInt32() & 0x04000000) === 0;
      const target = readOnly ? redirects[abs] : undefined;
      this.info = {path, access, disposition, redirect: target || null};
      if (target) { this.buf = Memory.allocUtf16String(target); args[0] = this.buf; }
    },
    onLeave(ret) {
      if (!this.info) return;
      const valid = !ret.isNull() && ret.toUInt32() !== 0xffffffff;
      const rec = Object.assign(this.info, {
        valid, handle: String(ret), size: valid ? fileSize(ret) : null,
        win32_error: valid ? null : this.lastError
      });
      if (rec.redirect) {
        handles.add(String(ret));
        state.redirected.push(rec);
        emit('redirect', rec);
      } else if (!valid) {
        emit('open_failed', rec);
      }
      if (rec.path.toLowerCase().endsWith('.dat')) state.file_opens.push(rec);
    }
  });
  break;
}

// ---- read accounting on redirected handles --------------------------
const readFile = Module.findExportByName('kernelbase.dll', 'ReadFile') ||
                 Module.findExportByName('kernel32.dll', 'ReadFile');
if (readFile !== null) {
  Interceptor.attach(readFile, {
    onEnter(args) { if (handles.has(String(args[0]))) { this.hit = true; this.cnt = args[3]; } },
    onLeave() {
      if (!this.hit) return;
      state.reads++;
      try { state.bytes_read += this.cnt.readU32(); } catch (e) {}
    }
  });
}

// ---- loader windows -------------------------------------------------
for (const [name, rva] of Object.entries({
  process_command_line: 0x1dca30, load_default_database: 0x1db990, load_database: 0x1dbc80
})) {
  Interceptor.attach(va(rva), {
    onEnter() { this.at = Date.now(); },
    onLeave(ret) {
      const rec = {name, ok: (ret.toUInt32() & 255) !== 0, ms: Date.now() - this.at};
      state.loads.push(rec);
      emit('loader', rec);
    }
  });
}

// ---- per-table factory census (no per-call messages) ----------------
Interceptor.attach(va(0x6fcab0), {
  onEnter(args) { this.table = args[0].toUInt32(); },
  onLeave(ret) {
    state.factory_calls++;
    const rec = state.census[this.table] || (state.census[this.table] = {calls: 0});
    rec.calls++;
    if (this.table === 3 && !ret.isNull()) {
      rec.non_null = (rec.non_null || 0) + 1;
      if (rec.first === undefined) rec.first = String(ret);
    }
  }
});

// ---- slot[17] archive loop (observed for table 0 on this build) ------
Interceptor.attach(va(0x6e5374), function () {
  if (state.slot17.length >= 64) return;
  const c = this.context;
  state.slot17.push({table: c.rsp.add(0x20).readU32(), ordinal: c.rsp.add(0x28).readU32()});
});

// ---- string constructor: bounded capture, error classification ------
// 0x1405F0670 builds every string in this build (917k calls during load), so decode a
// string only for the documented error convention (-1 length) and a sparse sample of the
// rest. Counting stays exact; decoding overhead stays negligible.
Interceptor.attach(va(0x5f0670), {
  onEnter(args) {
    if (args[1].isNull()) return;
    state.string_calls++;
    const length = args[2].toInt32();
    if (length !== -1 && (state.string_calls & 8191) !== 0) return;
    let text; try { text = args[1].readCString(); } catch (e) { return; }
    if (!text) return;
    state.diagnostic_total++;
    if (!/error|fail|invalid|corrupt|mismatch|cannot|unable|missing|not found/i.test(text)) return;
    if (state.diagnostics.length >= 300) return;
    const rec = {text: text.slice(0, 300), caller: String(this.returnAddress.sub(mod.base))};
    state.diagnostics.push(rec);
    emit('diagnostic', rec);
  }
});

emit('hooks_ready', {
  module: mod.path, base: String(mod.base), delta: String(mod.base.sub('0x140000000')),
  arch: Process.arch, redirects: opt.redirects.length
});

function pattern(text, wide) {
  const out = [];
  for (let i = 0; i < text.length; i++) {
    const c = text.charCodeAt(i);
    out.push((c & 0xff).toString(16).padStart(2, '0'));
    if (wide) out.push(((c >> 8) & 0xff).toString(16).padStart(2, '0'));
  }
  return out.join(' ');
}

function ranges() {
  return Process.enumerateRanges('rw-').concat(Process.enumerateRanges('r--'));
}

rpc.exports = {
  census() {
    return {factory_calls: state.factory_calls, census: state.census, redirects: state.redirected,
            file_opens: state.file_opens, loads: state.loads, reads: state.reads,
            bytes_read: state.bytes_read, diagnostic_total: state.diagnostic_total,
            string_calls: state.string_calls,
            diagnostics: state.diagnostics, slot17: state.slot17};
  },
  scan(text, wide) {
    const pat = pattern(text, wide), hits = [];
    for (const rg of ranges()) {
      if (hits.length >= 8) break;
      try { Memory.scanSync(rg.base, rg.size, pat).forEach(h => {
        if (hits.length < 8) hits.push({address: String(h.address), base: String(rg.base),
                                        size: rg.size, protection: rg.protection});
      }); } catch (e) {}
    }
    return hits;
  },
  club(dbid) {
    const pat = [];
    const hex = (mod.base.add(0x1d09cf8)).toString().replace(/^0x/, '').padStart(16, '0');
    for (let i = 14; i >= 0; i -= 2) pat.push(hex.substr(i, 2));
    const p = pat.join(' ');
    for (const rg of ranges()) {
      let hits = [];
      try { hits = Memory.scanSync(rg.base, rg.size, p); } catch (e) { continue; }
      for (const h of hits) {
        try {
          if (h.address.add(0x10).readU32() === dbid) {
            return {address: String(h.address), ordinal: h.address.add(8).readU32(),
                    dbid, uid: h.address.add(0x14).readU32()};
          }
        } catch (e) {}
      }
    }
    return null;
  },
  dump(addr, size) { return hexdump(ptr(addr), {length: size, ansi: false}); }
};
"""


# ---------------------------------------------------------------- helpers
def check(condition, reason):
    if not condition:
        raise AssertionError(reason)


def save(path: Path, data: bytes):
    """Write only inside scratch/w3_02_frida_l4, never into a read-only tree."""
    root = TASK.resolve()
    check(path.parent.resolve().is_relative_to(root), f"unsafe output directory: {path.parent}")
    for tree in (cfg.GAME_DIR, cfg.EDITOR_DIR, cfg.DB_DIR, cfg.FM24_DB_DIR,
                 cfg.FM27_MAIN_DIR, cfg.FM27_GAME_MAIN_DIR):
        check(not path.parent.resolve().is_relative_to(tree.resolve()),
              f"output lies in read-only tree: {tree}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        tmp = Path(handle.name)
    try:
        tmp.write_bytes(data)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def save_json(path: Path, obj):
    save(path, (json.dumps(obj, indent=2, ensure_ascii=True) + "\n").encode("utf-8"))


def preflight():
    import pefile
    from w2_01_fm27_reader import FACTORY

    raw = cfg.EDITOR_EXE.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    expected = json.loads(FACTORY.read_bytes())["sha256"]
    check(digest == expected, "editor.exe hash differs from W1 anchor evidence")
    pe = pefile.PE(data=raw, fast_load=True)
    try:
        pe.parse_data_directories(directories=[
            pefile.DIRECTORY_ENTRY[k] for k in
            ("IMAGE_DIRECTORY_ENTRY_IMPORT", "IMAGE_DIRECTORY_ENTRY_DELAY_IMPORT")])
        check(pe.OPTIONAL_HEADER.ImageBase == BASE and pe.FILE_HEADER.Machine == 0x8664,
              "unexpected PE base or architecture")
        anchors = {}
        for name, va in ANCHORS.items():
            rva = va - BASE
            section = pe.get_section_by_rva(rva)
            check(section is not None and section.Characteristics & 0x20000000,
                  f"{name} not in an executable section")
            off = pe.get_offset_from_rva(rva)
            anchors[name] = {"va": hex(va), "rva": hex(rva), "file_offset": hex(off),
                             "prefix": raw[off:off + 12].hex()}
    finally:
        pe.close()

    manifest = ET.parse(cfg.EDITOR_DIR / "AppxManifest.xml").getroot()
    identity = manifest.find("{*}Identity")
    apps = [dict(a.attrib) for a in manifest.findall("./{*}Applications/{*}Application")
            if a.get("Executable", "").lower() == cfg.EDITOR_EXE.name.lower()]
    check(identity is not None and apps, "package identity or application entry absent")
    versions = {}
    for name in ("frida", "frida-tools", "pywin32", "psutil"):
        try:
            versions[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            versions[name] = None
    return {"binary": str(cfg.EDITOR_EXE), "sha256": digest, "size": len(raw),
            "image_base": hex(BASE), "anchors": anchors,
            "manifest_identity": dict(identity.attrib), "manifest_applications": apps,
            "dependencies": versions,
            "scope": "static only; no process started, no DRM/package registration tested"}


# ---------------------------------------------------------------- live run
def run_live(timeout: float, redirects=(), argv=()):
    """Start exactly one editor.exe in a kill-on-close job and capture runtime evidence."""
    import frida
    import win32con
    import win32event
    import win32job
    import win32process

    profile = TASK / "runtime" / f"profile_{time.strftime('%Y%m%d_%H%M%S')}_{os.getpid()}"
    for sub in ("AppData/Roaming", "AppData/Local", "Temp", "Documents"):
        (profile / sub).mkdir(parents=True, exist_ok=True)
    save(profile / "workspace.txt", b"disposable W3-02 editor workspace\n")

    env = dict(os.environ)
    for key in ("APPDATA", "LOCALAPPDATA", "TEMP", "TMP", "USERPROFILE", "HOME"):
        env[key] = str(profile)
    env["HOMEDRIVE"], env["HOMEPATH"] = profile.drive, str(profile)[2:]
    env["FM27_W3_02_WORKSPACE"] = str(profile)

    capture = {
        "L4": 0, "status": "INCOMPLETE", "pid": None, "timeout_seconds": timeout,
        "argv": list(argv), "profile": str(profile),
        "redirects": [[str(a), str(b)] for a, b in redirects],
        "events": [], "spawned": False, "attached": False, "resumed": False,
        "exit_code": None, "process_cleaned_up": None,
    }
    process = thread = job = session = script = None
    started = time.monotonic()
    try:
        job = win32job.CreateJobObject(None, "")
        info = win32job.QueryInformationJobObject(job, win32job.JobObjectExtendedLimitInformation)
        info["BasicLimitInformation"]["LimitFlags"] = 0x2000  # kill on job close
        win32job.SetInformationJobObject(job, win32job.JobObjectExtendedLimitInformation, info)

        cmdline = subprocess.list2cmdline([str(cfg.EDITOR_EXE), *argv])
        process, thread, pid, _ = win32process.CreateProcess(
            None, cmdline, None, None, False,
            win32con.CREATE_SUSPENDED | win32con.CREATE_UNICODE_ENVIRONMENT,
            env, str(cfg.EDITOR_EXE.parent), win32process.STARTUPINFO())
        win32job.AssignProcessToJobObject(job, process)
        capture.update(pid=pid, spawned=True)

        session = frida.attach(pid)

        def on_message(message, _data):
            payload = message["payload"] if message["type"] == "send" else {
                "kind": "frida_error", "detail": str(message)[:400]}
            payload["elapsed"] = round(time.monotonic() - started, 3)
            capture["events"].append(payload)

        script = session.create_script(JS.replace("OPTIONS", json.dumps(
            {"redirects": [[str(a), str(b)] for a, b in redirects],
             "cwd": str(cfg.EDITOR_EXE.parent)})))
        script.on("message", on_message)
        script.load()
        capture["attached"] = True
        ready = next((e for e in capture["events"] if e["kind"] == "hooks_ready"), None)
        check(ready is not None, "Frida agent did not report all hooks installed")
        capture["module_base"] = ready["base"]
        capture["aslr_delta"] = ready["delta"]
        capture["arch"] = ready["arch"]

        win32process.ResumeThread(thread)
        capture["resumed"] = True
        wait = win32event.WaitForSingleObject(process, int(timeout * 1000))
        capture["observation_end"] = "process_exit" if wait == 0 else "timeout"

        if wait == 0:
            code = win32process.GetExitCodeProcess(process) & 0xffffffff
            capture["exit_code"] = code
        else:
            import win32gui
            windows = []

            def visit(hwnd, _):
                if win32process.GetWindowThreadProcessId(hwnd)[1] == pid and win32gui.IsWindowVisible(hwnd):
                    windows.append({"title": win32gui.GetWindowText(hwnd),
                                    "class": win32gui.GetClassName(hwnd)})
                return True

            win32gui.EnumWindows(visit, None)
            capture["visible_windows"] = windows
            # collect the runtime state from the still-attached process
            state = script.exports_sync.census()
            capture["runtime"] = state
            capture["slot2_probe"] = {
                "club_680": script.exports_sync.club(680),
                "club_680_dump": None,
            }
            try:
                capture["sentinel_scan"] = {
                    "ascii": script.exports_sync.scan(SENTINEL, False),
                    "utf16": script.exports_sync.scan(SENTINEL, True),
                }
            except Exception as exc:  # noqa: BLE001
                capture["sentinel_scan"] = {"ascii": [], "utf16": [], "error": str(exc)}
            if capture["slot2_probe"]["club_680"]:
                capture["slot2_probe"]["club_680_dump"] = script.exports_sync.dump(
                    capture["slot2_probe"]["club_680"]["address"], 0x170)
    except Exception as exc:  # noqa: BLE001 - report and clean up
        capture.update(failed_stage="live", exception_type=type(exc).__name__, error=str(exc))
    finally:
        try:
            if session is not None:
                session.detach()
        except Exception:  # noqa: BLE001
            pass
        if process is not None:
            try:
                if win32event.WaitForSingleObject(process, 0) != 0:
                    win32process.TerminateProcess(process, 1)
                capture["process_cleaned_up"] = win32event.WaitForSingleObject(process, 5000) == 0
            finally:
                for handle in (thread, process, job):
                    if handle is not None:
                        handle.Close()

    runtime = capture.get("runtime", {})
    capture["dat_paths"] = sorted({rec["path"] for rec in runtime.get("file_opens", [])})
    capture["status"] = ("OBSERVED" if runtime.get("census", {}).get("3", {}).get("calls")
                         else "BLOCKED")
    return capture


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--selftest", action="store_true",
                       help="verify PE/manifest anchors on disk; never starts the editor")
    group.add_argument("--run", action="store_true",
                       help="start one isolated editor.exe with Frida hooks and capture evidence")
    parser.add_argument("--timeout", type=float, default=60.0)
    parser.add_argument("--redirect", action="store_true",
                       help="redirect server/client .dat reads to scratch/w3_02_frida_l4/mutated_db")
    parser.add_argument("--editor-arg", action="append", default=[])
    args = parser.parse_args(argv)
    if not 0 < args.timeout <= 600:
        parser.error("--timeout must be in (0, 600]")

    try:
        static = preflight()
        if args.selftest:
            check(static["anchors"]["load_database"]["va"] == "0x1401dbc80",
                  "missing static load_database anchor")
            check(static["anchors"]["row_factory"]["va"] == "0x1406fcab0",
                  "missing static row factory anchor")
            print(f"Static selftest PASS: {len(static['anchors'])} anchors, "
                  f"sha256 {static['sha256'][:16]}..., L4 not attempted")
            return 0

        redirects = []
        if args.redirect:
            # editor.exe loads from its own 2700_fm directory, not from the game tree,
            # so both locations are registered for the same rebuilt copy.
            editor_db = cfg.EDITOR_DIR / "shared" / "data" / "database" / "db" / "2700" / "2700_fm"
            for name in ("server", "client"):
                copy = MUTATED / f"{name}_db.dat"
                check(copy.is_file(), f"missing rebuilt copy: {copy}")
                for base in (editor_db, cfg.DB_DIR):
                    original = base / f"{name}_db.dat"
                    if original.is_file():
                        redirects.append((original, copy))
        capture = run_live(args.timeout, redirects, args.editor_arg)
        capture["preflight"] = static
        save_json(OUT / "frida_dynamic_capture.json", capture)
    except AssertionError as exc:
        print(f"validation: {exc}", file=sys.stderr)
        return 1
    except (OSError, ImportError, ValueError, KeyError, ET.ParseError) as exc:
        print(f"fatal: {exc}", file=sys.stderr)
        return 2

    runtime = capture.get("runtime", {})
    print(f"status={capture['status']} pid={capture['pid']} "
          f"aslr_delta={capture.get('aslr_delta')} opens={len(runtime.get('file_opens', []))} "
          f"redirects={len(runtime.get('redirects', []))} "
          f"factory={runtime.get('factory_calls', 0)} cleaned={capture['process_cleaned_up']}")
    print(f"evidence: {OUT / 'frida_dynamic_capture.json'}")
    if capture.get("failed_stage") or capture["process_cleaned_up"] is False:
        return 2
    return 0 if capture["status"] == "OBSERVED" else 1


if __name__ == "__main__":
    sys.exit(main())
