"""Probe 7: walk a live CLUB object's pointer fields for readable strings."""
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
const m = Process.getModuleByName('editor.exe');
const va = r => m.base.add(r);
const objects = [];
Interceptor.attach(va(0x6fcab0), {
  onEnter(a) { this.t = a[0].toUInt32(); },
  onLeave(r) { if (this.t === 3 && !r.isNull()) objects.push(r); }
});
send({k:'ready'});

function printable(p) {
  try {
    const s = p.readUtf8String(48);
    if (!s || s.length < 4) return null;
    for (const ch of s) { const c = ch.charCodeAt(0); if (c < 32 || c > 126) return null; }
    return s;
  } catch (e) { return null; }
}
rpc.exports = {
  count() { return objects.length; },
  probe(idx) {
    const o = objects[idx];
    if (!o) return null;
    const out = {index: idx, addr: String(o), fields: []};
    for (let d = 0; d < 0x170; d += 8) {
      let q;
      try { q = o.add(d).readPointer(); } catch (e) { continue; }
      const v = q.toUInt64();
      if (v.compare(0x10000) < 0) continue;
      const rec = {off: d, ptr: String(q)};
      const direct = printable(q);
      if (direct) rec.text = direct;
      // follow one more level: maybe a {ptr,len} struct
      try {
        const inner = q.readPointer();
        const t2 = printable(inner);
        if (t2) rec.inner_text = t2;
        const len = q.add(8).readU32();
        if (len > 0 && len < 200) rec.len_at_plus8 = len;
        const len2 = q.readU32();
        if (len2 > 0 && len2 < 200) rec.len_at_plus0 = len2;
      } catch (e) {}
      out.fields.push(rec);
    }
    return out;
  },
  dump(a, n) { return hexdump(ptr(a), {length:n, ansi:false}); }
};
'''


def main():
    timeout = float(sys.argv[1]) if len(sys.argv) > 1 else 60.0
    idx = int(sys.argv[2]) if len(sys.argv) > 2 else 464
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
        script = session.create_script(JS)
        script.on("message", lambda m, d: ready.set() if m.get("payload", {}).get("k") == "ready" else None)
        script.load()
        ready.wait(5)
        win32process.ResumeThread(thread)
        win32event.WaitForSingleObject(proc, int(timeout * 1000))
        print("objects", script.exports_sync.count(), flush=True)
        for i in (idx,):
            r = script.exports_sync.probe(i)
            print(f"--- object[{i}] {r['addr'] if r else None}")
            if not r:
                continue
            print(script.exports_sync.dump(r["addr"], 0x170))
            for f in r["fields"]:
                if f.get("text") or f.get("inner_text") or f.get("len_at_plus8") or f.get("len_at_plus0"):
                    print("   ", f)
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
