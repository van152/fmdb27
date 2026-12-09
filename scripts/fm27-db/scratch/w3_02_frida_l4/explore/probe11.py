"""Probe 11: dump one CLUB object (by DBID) for stock vs mutated differential."""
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

rpc.exports = {
  find(dbid) {
    const vt = m.base.add(0x1d09cf8);
    const hex = '0000000141d09cf8';
    const pat = [];
    for (let i = 14; i >= 0; i -= 2) pat.push(hex.substr(i, 2));
    const pattern = pat.join(' ');
    const out = [];
    for (const rg of Process.enumerateRanges('rw-')) {
      let hits = [];
      try { hits = Memory.scanSync(rg.base, rg.size, pattern); } catch (e) { continue; }
      for (const h of hits) {
        try {
          if (h.address.add(0x10).readU32() === dbid) out.push(String(h.address));
        } catch (e) {}
        if (out.length >= 3) return out;
      }
    }
    return out;
  },
  words(addr, n) {
    addr = ptr(addr);
    const o = [];
    for (let d = 0; d < n; d += 8) {
      let v = null;
      try { v = addr.add(d).readPointer().toString(); } catch (e) { v = 'ERR'; }
      o.push([d, v]);
    }
    return o;
  },
  text(addr) {
    const r = [];
    const o = ptr(addr);
    for (let d = 0; d < 0x170; d += 8) {
      try {
        const p = o.add(d).readPointer();
        if (p.toUInt64().compare(0x10000) < 0) continue;
        const s = p.readUtf8String(40);
        if (s && s.length >= 4 && /^[\x20-\x7e]+$/.test(s)) r.push([d, s]);
      } catch (e) {}
    }
    return r;
  }
};
'''


def main():
    timeout = float(sys.argv[1]) if len(sys.argv) > 1 else 60.0
    mode = sys.argv[2] if len(sys.argv) > 2 else "stock"
    dbid = int(sys.argv[3]) if len(sys.argv) > 3 else 680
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
        addrs = script.exports_sync.find(dbid)
        print(f"mode={mode} dbid={dbid} objects={addrs}", flush=True)
        res = {"mode": mode, "dbid": dbid, "objects": []}
        for a in addrs[:1]:
            res["objects"].append({"addr": a,
                                   "words": script.exports_sync.words(int(a, 16), 0x170),
                                   "text": script.exports_sync.text(int(a, 16))})
        (work / f"obj_{mode}_{dbid}.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
        print("saved")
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
