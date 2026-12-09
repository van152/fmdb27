"""Probe 10: poll memory during load to catch the decompressed table_3 payload."""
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
send({k:'ready', base:String(m.base)});

function pat(s) {
  const o = [];
  for (let i = 0; i < s.length; i++) o.push(s.charCodeAt(i).toString(16).padStart(2,'0'));
  return o.join(' ');
}
rpc.exports = {
  poll() {
    const p = pat(opt.sentinel);
    const t0 = Date.now();
    for (const rg of Process.enumerateRanges('rw-').concat(Process.enumerateRanges('r--'))) {
      if (rg.file && rg.file.path && rg.file.path.indexOf('editor.exe') >= 0) continue;
      let hits = [];
      try { hits = Memory.scanSync(rg.base, rg.size, p); } catch (e) { continue; }
      if (hits.length) {
        const h = hits[0];
        let ctx = null, back = null;
        try { ctx = h.address.sub(40).readUtf8String(120); } catch (e) {}
        try { back = h.address.sub(8).readU32(); } catch (e) {}
        // who points at it?
        const owners = [];
        for (const r2 of Process.enumerateRanges('rw-')) {
          try {
            Memory.scanSync(r2.base, r2.size, h.address.sub(4).toMatchPattern())
              .forEach(x => { if (owners.length < 5) owners.push(String(x.address)); });
            Memory.scanSync(r2.base, r2.size, h.address.toMatchPattern())
              .forEach(x => { if (owners.length < 5) owners.push('raw@' + x.address); });
          } catch (e) {}
          if (owners.length >= 5) break;
        }
        return {found:true, address:String(h.address), base:String(rg.base), size:rg.size,
                protection:rg.protection, context:ctx, len_field:back, owners,
                object_guess: hit_owner(h.address), ms:Date.now()-t0};
      }
    }
    return {found:false, ms:Date.now()-t0};
  }
};

function hit_owner(h) {
  const VT = m.base.add(0x1d09cf8);
  for (let d = 0; d <= 0x200; d += 8) {
    try {
      const cand = h.sub(d);
      if (cand.readPointer().equals(VT)) {
        return {object:String(cand), field_offset:d,
                ordinal:cand.add(8).readU32(), dbid:cand.add(0x10).readU32(), uid:cand.add(0x14).readU32()};
      }
    } catch (e) {}
  }
  return null;
}
'''


def main():
    total = float(sys.argv[1]) if len(sys.argv) > 1 else 60.0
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
    found = None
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
        t0 = time.monotonic()
        print(f"pid={pid} polling {total}s", flush=True)
        while time.monotonic() - t0 < total:
            if win32event.WaitForSingleObject(proc, 0) == 0:
                print("process exited early", flush=True)
                break
            r = script.exports_sync.poll()
            if r.get("found"):
                r["seconds"] = round(time.monotonic() - t0, 2)
                found = r
                print(json.dumps(r, indent=1, ensure_ascii=False), flush=True)
                break
            time.sleep(0.5)
        if not found:
            print("sentinel not observed during load window", flush=True)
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
    (work / "probe10.json").write_text(json.dumps(found, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
