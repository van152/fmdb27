"""Probe 13: scan ASCII vs UTF-16LE for a known club name (stock)."""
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
send({k:'ready'});
function pat8(s) {
  const o = [];
  for (let i = 0; i < s.length; i++) o.push(s.charCodeAt(i).toString(16).padStart(2,'0'));
  return o.join(' ');
}
function pat16(s) {
  const o = [];
  for (let i = 0; i < s.length; i++) {
    const c = s.charCodeAt(i);
    o.push((c & 0xff).toString(16).padStart(2,'0'));
    o.push(((c >> 8) & 0xff).toString(16).padStart(2,'0'));
  }
  return o.join(' ');
}
rpc.exports = {
  scan(text) {
    const res = {ascii: [], utf16: [], utf16_swap: []};
    const p8 = pat8(text), p16 = pat16(text);
    const mod = m.base, end = mod.add(m.size);
    for (const rg of Process.enumerateRanges('rw-').concat(Process.enumerateRanges('r--'))) {
      try {
        if (res.ascii.length < 5)
          Memory.scanSync(rg.base, rg.size, p8).forEach(h => { if (res.ascii.length < 5) res.ascii.push(String(h.address)); });
        if (res.utf16.length < 5)
          Memory.scanSync(rg.base, rg.size, p16).forEach(h => { if (res.utf16.length < 5) res.utf16.push(String(h.address)); });
      } catch (e) {}
    }
    
    return res;
  }
};
'''


def main():
    timeout = float(sys.argv[1]) if len(sys.argv) > 1 else 45.0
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
        script = session.create_script(JS)
        script.on("message", lambda m, d: ready.set() if m.get("payload", {}).get("k") == "ready" else None)
        script.load()
        ready.wait(5)
        win32process.ResumeThread(thread)
        win32event.WaitForSingleObject(proc, int(timeout * 1000))
        print(text, json.dumps(script.exports_sync.scan(text)), flush=True)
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
