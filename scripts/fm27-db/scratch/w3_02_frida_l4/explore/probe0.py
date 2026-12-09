"""Minimal spawn probe: can editor.exe start, and what does it open?

Exploratory only. Never writes to <game-root>. Kills only the process it created.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
import fm27_config as cfg  # noqa: E402

import frida  # noqa: E402
import win32con  # noqa: E402
import win32event  # noqa: E402
import win32process  # noqa: E402

JS = r'''
const m = Process.getModuleByName('editor.exe');
const seen = new Set();
function ev(o){ send(o); }
for (const mod of ['kernelbase.dll','kernel32.dll']) {
  const a = Module.findExportByName(mod, 'CreateFileW');
  if (a === null) continue;
  Interceptor.attach(a, {
    onEnter(args) {
      if (args[0].isNull()) return;
      let p; try { p = args[0].readUtf16String(); } catch(e){ return; }
      this.p = p; this.acc = args[1].toUInt32(); this.disp = args[4].toUInt32();
    },
    onLeave(ret) {
      if (!this.p) return;
      const ok = !ret.isNull() && ret.toUInt32() !== 0xffffffff;
      ev({k:'file', p:this.p, acc:this.acc, disp:this.disp, ok, err: ok?null:this.lastError});
    }
  });
  break;
}
ev({k:'ready', base:String(m.base), delta:String(m.base.sub('0x140000000')), arch:Process.arch});
'''

def main():
    timeout = float(sys.argv[1]) if len(sys.argv) > 1 else 8.0
    argv_extra = sys.argv[2:]
    work = cfg.SCRATCH_DIR / "w3_02_frida_l4" / "explore"
    work.mkdir(parents=True, exist_ok=True)
    profile = work / f"profile_{int(time.time())}"
    for sub in ("AppData/Roaming", "AppData/Local", "Temp", "Documents"):
        (profile / sub).mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    for k in ("APPDATA", "LOCALAPPDATA", "TEMP", "TMP", "USERPROFILE", "HOME"):
        env[k] = str(profile)
    env["HOMEDRIVE"], env["HOMEPATH"] = profile.drive, str(profile)[2:]

    events = []
    proc = thread = session = None
    started = time.monotonic()
    try:
        cmd = subprocess.list2cmdline([str(cfg.EDITOR_EXE), *argv_extra])
        proc, thread, pid, _ = win32process.CreateProcess(
            None, cmd, None, None, False,
            win32con.CREATE_SUSPENDED | win32con.CREATE_UNICODE_ENVIRONMENT,
            env, str(cfg.EDITOR_EXE.parent), win32process.STARTUPINFO())
        print(f"spawned pid={pid}", flush=True)
        session = frida.attach(pid)
        right = threading.Event()
        script = session.create_script(JS)
        script.on("message", lambda m, d: (events.append(m["payload"] if m["type"] == "send" else m),
                                          right.set() if m.get("payload", {}).get("k") == "ready" else None))
        script.load()
        right.wait(3)
        win32process.ResumeThread(thread)
        print("resumed", flush=True)
        rc = win32event.WaitForSingleObject(proc, int(timeout * 1000))
        alive = rc != 0
        print(f"wait={rc} alive={alive}", flush=True)
        if alive:
            import win32gui
            wins = []
            def cb(h, _):
                if win32process.GetWindowThreadProcessId(h)[1] == pid:
                    wins.append((win32gui.GetClassName(h), win32gui.GetWindowText(h), win32gui.IsWindowVisible(h)))
                return True
            win32gui.EnumWindows(cb, None)
            for w in wins:
                print("window", w, flush=True)
            import psutil
            try:
                pr = psutil.Process(pid)
                print("exe:", pr.exe(), "threads:", pr.num_threads(), flush=True)
            except Exception as exc:
                print("psutil:", exc, flush=True)
        else:
            print("exit", win32process.GetExitCodeProcess(proc), flush=True)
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

    dats = [e for e in events if e.get("k") == "file" and ".dat" in str(e.get("p", "")).lower()]
    print(f"\nevents={len(events)} dat_open={len(dats)}")
    for e in events[:5]:
        print("  head", json.dumps(e, ensure_ascii=False)[:200])
    for e in dats[:40]:
        print("  dat", "OK " if e["ok"] else "ERR", e["p"][-90:], hex(e["acc"]))
    (work / "probe0.json").write_text(json.dumps(
        {"argv": argv_extra, "elapsed": time.monotonic() - started, "events": events},
        indent=1, ensure_ascii=False), encoding="utf-8")

if __name__ == "__main__":
    main()
