"""Probe 9: prove bytes are read from the redirected handle."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
import fm27_config as cfg  # noqa: E402

import frida  # noqa: E402
import win32con  # noqa: E402
import win32event  # noqa: E402
import win32process  # noqa: E402

JS = r'''
const opt = OPTIONS;
const m = Process.getModuleByName('editor.exe');
const va = r => m.base.add(r);
const SENT = opt.sentinel;
function key(s) { return s.replace(/^\\\\\?\\/, '').replace(/\//g, '\\').toLowerCase(); }
const copies = Object.create(null);
for (const [o, c] of opt.redirects) copies[key(o)] = c;
const redirHandles = new Set();
const stats = {opens:0, redirected:0, reads:0, bytes:0, mapped:0, sentinelInBuffer:0, magicInBuffer:0, buffers:[]};

// --- CreateFileW ---
for (const mod of ['kernelbase.dll', 'kernel32.dll']) {
  const a = Module.findExportByName(mod, 'CreateFileW');
  if (a === null) continue;
  Interceptor.attach(a, {
    onEnter(args) {
      if (args[0].isNull()) return;
      let p; try { p = args[0].readUtf16String(); } catch (e) { return; }
      if (!/\.dat$/i.test(p)) return;
      stats.opens++;
      const k = key(p), abs = /^(?:[a-z]:|\\)/.test(k) ? k : key(opt.cwd) + '\\' + k;
      const acc = args[1].toUInt32(), disp = args[4].toUInt32();
      const ro = (acc & ~0x801200a9) === 0 && disp === 3 && (args[5].toUInt32() & 0x04000000) === 0;
      const c = ro ? copies[abs] : undefined;
      this.redir = !!c;
      if (c) { this.buf = Memory.allocUtf16String(c); args[0] = this.buf; stats.redirected++; }
    },
    onLeave(ret) {
      if (this.redir && !ret.isNull()) redirHandles.add(String(ret));
    }
  });
  break;
}

// --- ReadFile ---
const ReadFile = Module.findExportByName('kernelbase.dll', 'ReadFile') ||
                 Module.findExportByName('kernel32.dll', 'ReadFile');
Interceptor.attach(ReadFile, {
  onEnter(args) {
    if (!redirHandles.has(String(args[0]))) return;
    this.hit = true; this.buf = args[1]; this.n = args[2].toUInt32(); this.pnbr = args[3];
  },
  onLeave(ret) {
    if (!this.hit) return;
    stats.reads++;
    let read = 0;
    try { read = this.pnbr.readU32(); } catch (e) { read = 0; }
    stats.bytes += read;
    try {
      const head = this.buf.readByteArray(Math.min(Math.max(read, 1), 64));
      const view = new Uint8Array(head);
      let txt = '';
      for (let i = 0; i < view.length; i++) txt += String.fromCharCode(view[i]);
      if (txt.indexOf('FM27_L4') >= 0) stats.sentinelInBuffer++;
      if (view[0] === 0x03 && view[1] === 0x01) stats.magicInBuffer++;
      if (stats.buffers.length < 6) {
        let hex = '';
        for (let i = 0; i < 24; i++) hex += view[i].toString(16).padStart(2,'0');
        stats.buffers.push({addr:String(this.buf), first24:hex, size:read});
      }
    } catch (e) {}
  }
});

// --- MapViewOfFile ---
const MV = Module.findExportByName('kernelbase.dll', 'MapViewOfFile') ||
           Module.findExportByName('kernel32.dll', 'MapViewOfFile');
if (MV) Interceptor.attach(MV, { onLeave(r) { if (!r.isNull()) stats.mapped++; } });

send({k:'ready'});
rpc.exports = { stats() { return stats; } };
'''


def main():
    timeout = float(sys.argv[1]) if len(sys.argv) > 1 else 60.0
    mut = cfg.SCRATCH_DIR / "w3_02_frida_l4" / "mutated_db_mu"
    work = cfg.SCRATCH_DIR / "w3_02_frida_l4" / "explore"
    profile = work / f"profile_{int(time.time())}"
    for sub in ("AppData/Roaming", "AppData/Local", "Temp", "Documents"):
        (profile / sub).mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    for k in ("APPDATA", "LOCALAPPDATA", "TEMP", "TMP", "USERPROFILE", "HOME"):
        env[k] = str(profile)
    env["HOMEDRIVE"], env["HOMEPATH"] = profile.drive, str(profile)[2:]

    edb = cfg.EDITOR_DIR / "shared" / "data" / "database" / "db" / "2700" / "2700_fm"
    redirects = [(str(edb / f"{n}_db.dat"), str(mut / f"{n}_db.dat")) for n in ("server", "client")]

    proc = thread = session = script = None
    try:
        proc, thread, pid, _ = win32process.CreateProcess(
            None, subprocess.list2cmdline([str(cfg.EDITOR_EXE)]), None, None, False,
            win32con.CREATE_SUSPENDED | win32con.CREATE_UNICODE_ENVIRONMENT,
            env, str(cfg.EDITOR_EXE.parent), win32process.STARTUPINFO())
        session = frida.attach(pid)
        ready = threading.Event()
        script = session.create_script(JS.replace("OPTIONS", json.dumps(
            {"redirects": redirects, "cwd": str(cfg.EDITOR_EXE.parent),
             "sentinel": "FM27_L4_VERIFIED_CLUB"})))
        script.on("message", lambda m, d: ready.set() if m.get("payload", {}).get("k") == "ready" else None)
        script.load()
        ready.wait(5)
        win32process.ResumeThread(thread)
        win32event.WaitForSingleObject(proc, int(timeout * 1000))
        st = script.exports_sync.stats()
        print(json.dumps(st, indent=1))
    except Exception as exc:
        print("EXC", type(exc).__name__, exc, flush=True)
    finally:
        try:
            if session:
                session.detach()
        except Exception:
            pass
        if proc:
            if win32event.WaitForSingleObject(proc, 0) != 0:
                win32process.TerminateProcess(proc, 1)
            win32event.WaitForSingleObject(proc, 5000)
            print("cleaned", flush=True)
            for h in (thread, proc):
                if h:
                    h.Close()


if __name__ == "__main__":
    main()
