"""Probe 5: locate name field offset inside a live CLUB object."""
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
const VT = va(0x1d09cf8);
const objects = [];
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
Interceptor.attach(va(0x6fcab0), {
  onEnter(a) { this.t = a[0].toUInt32(); },
  onLeave(r) { if (this.t === 3 && !r.isNull() && objects.length < 200000) objects.push(r); }
});
send({k:'ready'});

function pat(s) {
  const o = [];
  for (let i = 0; i < s.length; i++) o.push(s.charCodeAt(i).toString(16).padStart(2, '0'));
  return o.join(' ');
}
rpc.exports = {
  scanOwners(text) {
    const out = [];
    const p = pat(text);
    for (const rg of Process.enumerateRanges('r--')) {
      let hits = [];
      try { hits = Memory.scanSync(rg.base, rg.size, p); } catch (e) { continue; }
      for (const h of hits) {
        if (out.length >= 6) break;
        // walk back looking for the CLUB vtable
        let owner = null, off = null;
        for (let d = 0; d <= 0x400; d += 8) {
          const cand = h.address.sub(d);
          try { if (cand.readPointer().equals(VT)) { owner = cand; off = d; break; } } catch (e) {}
        }
        let near = null;
        try { near = h.address.sub(32).readUtf8String(64); } catch (e) { near = '<undecodable>'; }
        out.push({hit: String(h.address), owner: String(owner), offset: off, near});
      }
    }
    return out;
  },
  liveDbid(dbid) {
    const out = [];
    for (const o of objects) {
      try { if (o.add(0x10).readU32() === dbid) out.push(String(o)); } catch (e) {}
      if (out.length >= 4) break;
    }
    return out;
  },
  dump(a, n) { return hexdump(ptr(a), {length:n, ansi:false}); },
  ptrs(a, n) {
    const o = [];
    for (let d = 0; d < n; d += 8) {
      const p = ptr(a).add(d).readPointer();
      o.push([d, String(p)]);
    }
    return o;
  },
  str(addr, max) {
    try { return addr.readUtf8String(max); } catch (e) { return null; }
  },
  readU32(a, off) { return ptr(a).add(off).readU32(); },
  total() { return objects.length; }
};
'''


def main():
    timeout = float(sys.argv[1]) if len(sys.argv) > 1 else 55.0
    text = sys.argv[2] if len(sys.argv) > 2 else "Manchester United"
    work = cfg.SCRATCH_DIR / "w3_02_frida_l4" / "explore"
    profile = work / f"profile_{int(time.time())}"
    for sub in ("AppData/Roaming", "AppData/Local", "Temp", "Documents"):
        (profile / sub).mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    for k in ("APPDATA", "LOCALAPPDATA", "TEMP", "TMP", "USERPROFILE", "HOME"):
        env[k] = str(profile)
    env["HOMEDRIVE"], env["HOMEPATH"] = profile.drive, str(profile)[2:]

    proc = thread = session = script = None
    try:
        proc, thread, pid, _ = win32process.CreateProcess(
            None, subprocess.list2cmdline([str(cfg.EDITOR_EXE)]), None, None, False,
            win32con.CREATE_SUSPENDED | win32con.CREATE_UNICODE_ENVIRONMENT,
            env, str(cfg.EDITOR_EXE.parent), win32process.STARTUPINFO())
        session = frida.attach(pid)
        ready = threading.Event()
        script = session.create_script(JS.replace("OPTIONS", json.dumps(
            {"redirects": [], "cwd": str(cfg.EDITOR_EXE.parent)})))
        script.on("message", lambda m, d: ready.set() if m.get("payload", {}).get("k") == "ready" else None)
        script.load()
        ready.wait(5)
        win32process.ResumeThread(thread)
        win32event.WaitForSingleObject(proc, int(timeout * 1000))
        print("pid", pid, "objects", script.exports_sync.total(), flush=True)
        owners = script.exports_sync.scan_owners(text)
        print(f"owners of {text!r}:")
        for o in owners:
            print("  ", o)
        for o in owners[:2]:
            if o["owner"] and o["owner"] != "0x0":
                print("---- object", o["owner"], "name offset", hex(o["offset"]))
                print(script.exports_sync.dump(o["owner"], 0x170))
        for dbid in (57,):
            live = script.exports_sync.live_dbid(dbid)
            print("live dbid", dbid, live)
            for a in live[:1]:
                print(script.exports_sync.dump(a, 0x170))
                for d, p in script.exports_sync.ptrs(a, 0x170):
                    if p != "0x0" and int(p, 16) > 0x1000000:
                        s = script.exports_sync.str(int(p, 16), 48)
                        if s and s.isprintable() and len(s) > 3:
                            print(f"   +{d:#05x} -> {p} = {s!r}")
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
