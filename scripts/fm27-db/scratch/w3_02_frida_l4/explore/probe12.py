"""Probe 12: two-level pointer walk of CLUB 680 in the running editor."""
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
function key(s) { return s.replace(/^\\\\\?\\/, '').replace(/\//g, '\\').toLowerCase(); }
const copies = Object.create(null);
for (const [o, c] of opt.redirects) copies[key(o)] = c;
for (const mod of ['kernelbase.dll', 'kernel32.dll']) {
  const a = Module.findExportByName(mod, 'CreateFileW');
  if (a === null) continue;
  Interceptor.attach(a, {
    onEnter(args) {
      if (args[0].isNull()) return;
      let p; try { p = args[0].readUtf16String(); } catch (e) { return; }
      if (!/\.dat$/i.test(p)) return;
      const k = key(p), abs = /^(?:[a-z]:|\\)/.test(k) ? k : key(opt.cwd) + '\\' + k;
      const acc = args[1].toUInt32();
      const c = ((acc & ~0x801200a9) === 0 && args[4].toUInt32() === 3) ? copies[abs] : undefined;
      if (c) { this.buf = Memory.allocUtf16String(c); args[0] = this.buf; }
    }
  });
  break;
}
send({k:'ready'});

function stringsIn(addr, size) {
  const out = [];
  try {
    const bytes = new Uint8Array(addr.readByteArray(size));
    let cur = '', start = 0;
    for (let i = 0; i <= bytes.length; i++) {
      const c = i < bytes.length ? bytes[i] : 0;
      if (c >= 32 && c <= 126) { if (!cur) start = i; cur += String.fromCharCode(c); }
      else { if (cur.length >= 4) out.push({off:start, text:cur}); cur = ''; }
    }
  } catch (e) {}
  return out;
}

rpc.exports = {
  find(dbid) {
    const pat = [];
    const hex = '0000000141d09cf8';
    for (let i = 14; i >= 0; i -= 2) pat.push(hex.substr(i, 2));
    const pattern = pat.join(' ');
    for (const rg of Process.enumerateRanges('rw-')) {
      let hits = [];
      try { hits = Memory.scanSync(rg.base, rg.size, pattern); } catch (e) { continue; }
      for (const h of hits) {
        try { if (h.address.add(0x10).readU32() === dbid) return String(h.address); } catch (e) {}
      }
    }
    return null;
  },
  walk(addr) {
    const o = ptr(addr), out = [];
    for (let d = 0; d < 0x170; d += 8) {
      let p;
      try { p = o.add(d).readPointer(); } catch (e) { continue; }
      if (parseInt(p.toString(), 16) < 0x10000) continue;
      const rec = {off:d, ptr:String(p)};
      const s1 = stringsIn(p, 64);
      if (s1.length) rec.at_ptr = s1;
      try {
        const q = p.readPointer();
        const s2 = stringsIn(q, 64);
        if (s2.length) rec.at_ptr_ptr = {inner:String(q), found:s2};
      } catch (e) {}
      out.push(rec);
    }
    return out;
  },
  probeString(text) {
    const pat = [];
    for (let i = 0; i < text.length; i++) pat.push(text.charCodeAt(i).toString(16).padStart(2,'0'));
    const p = pat.join(' '), hits = [];
    for (const rg of Process.enumerateRanges('r--')) {
      if (hits.length >= 5) break;
      try { Memory.scanSync(rg.base, rg.size, p).forEach(h => hits.push(String(h.address))); } catch (e) {}
    }
    return hits;
  }
};
'''


def main():
    timeout = float(sys.argv[1]) if len(sys.argv) > 1 else 50.0
    mode = sys.argv[2] if len(sys.argv) > 2 else "stock"
    work = cfg.SCRATCH_DIR / "w3_02_frida_l4" / "explore"
    profile = work / f"profile_{int(time.time())}"
    for sub in ("AppData/Roaming", "AppData/Local", "Temp", "Documents"):
        (profile / sub).mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    for k in ("APPDATA", "LOCALAPPDATA", "TEMP", "TMP", "USERPROFILE", "HOME"):
        env[k] = str(profile)
    env["HOMEDRIVE"], env["HOMEPATH"] = profile.drive, str(profile)[2:]

    redirects = []
    if mode == "mutated":
        mut = cfg.SCRATCH_DIR / "w3_02_frida_l4" / "mutated_db_mu"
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
            {"redirects": redirects, "cwd": str(cfg.EDITOR_EXE.parent)})))
        script.on("message", lambda m, d: ready.set() if m.get("payload", {}).get("k") == "ready" else None)
        script.load()
        ready.wait(5)
        win32process.ResumeThread(thread)
        win32event.WaitForSingleObject(proc, int(timeout * 1000))
        a = script.exports_sync.find(680)
        print(f"mode={mode} object={a}", flush=True)
        if a:
            walk = script.exports_sync.walk(a)
            for rec in walk:
                if rec.get("at_ptr") or rec.get("at_ptr_ptr"):
                    print(hex(rec["off"]), rec["ptr"], json.dumps(
                        {k: rec[k] for k in ("at_ptr", "at_ptr_ptr") if k in rec}, ensure_ascii=False)[:260])
            for target in ("Manchester United", "FM27_L4_VERIFIED_CLUB"):
                print(f"scan {target!r}:", script.exports_sync.probe_string(target))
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
