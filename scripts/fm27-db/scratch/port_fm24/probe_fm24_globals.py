#!/usr/bin/env python3
"""Runtime probe for the FM24 editor: launch it isolated, attach Frida, and dump the
candidate global pointers found by static analysis.

Read-only w.r.t. the game install and the user's Documents: the editor runs with a
disposable USERPROFILE/APPDATA/TEMP under scratch/, inside a kill-on-close Job object.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import frida
import win32con
import win32job
import win32process

EXE = Path(r"<steam-lib>/steamapps/common/Football Manager 2024 Editor\editor.exe")
OUT = Path(__file__).resolve().parent / "out" / "probe"

CANDIDATES = {
    "db": 0x1ABD878,
    "rgm": 0x1ABD830,
    "g_1abd470": 0x1ABD470,
    "g_1abdff0": 0x1ABDFF0,
    "g_1abf5c0": 0x1ABF5C0,
    "g_1abd468": 0x1ABD468,
}

JS = r"""
let mod = null;
try { mod = Process.getModuleByName('editor.exe'); } catch (e) { send({kind:'nomod', error:String(e)}); }
const va = r => { if (!mod) mod = Process.getModuleByName('editor.exe'); return mod.base.add(r); };
const G = CANDIDATES;
const t0 = Date.now();
let finished = false;
function emit(kind, extra) { send(Object.assign({kind, ms: Date.now() - t0}, extra)); }
function hex(p) { try { return p.toString(); } catch (e) { return null; } }
function probe() {
  if (finished) return;
  const out = {};
  try {
    for (const k in G) {
      const slot = va(G[k]);
      let v = null, vt = null;
      try { v = slot.readPointer(); } catch (e) {}
      if (v && !v.isNull()) {
        try { vt = v.readPointer().toString(); } catch (e) {}
      }
      out[k] = {ptr: v ? v.toString() : null, vtable: vt};
    }
    const db = va(G.db).readPointer();
    const rgm = va(G.rgm).readPointer();
    emit(db.isNull() ? 'wait' : 'globals', out);
    if (!db.isNull() && !rgm.isNull()) {
      finished = true;
      emit('done', out);
    }
  } catch (e) {
    emit('err', {error: String(e)});
  }
}
setInterval(probe, 600);
probe();
"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", default=str(EXE))
    ap.add_argument("--timeout", type=float, default=150)
    ap.add_argument("--no-isolate", action="store_true")
    args = ap.parse_args()
    exe = Path(args.exe)
    if not exe.is_file():
        print(f"error: {exe} not found", file=sys.stderr)
        return 2

    profile = OUT / f"run_{time.strftime('%Y%m%d_%H%M%S')}_{os.getpid()}"
    profile.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    if not args.no_isolate:
        for sub in ("Documents/Sports Interactive/Football Manager 2024 Editor",
                    "AppData/Roaming", "AppData/Local", "Temp"):
            (profile / sub).mkdir(parents=True, exist_ok=True)
        for k in ("APPDATA", "LOCALAPPDATA", "TEMP", "TMP", "USERPROFILE", "HOME"):
            env[k] = str(profile)
        env["HOMEDRIVE"], env["HOMEPATH"] = profile.drive, str(profile)[2:]

    job = win32job.CreateJobObject(None, "")
    info = win32job.QueryInformationJobObject(job, win32job.JobObjectExtendedLimitInformation)
    info["BasicLimitInformation"]["LimitFlags"] = 0x2000
    win32job.SetInformationJobObject(job, win32job.JobObjectExtendedLimitInformation, info)

    cmdline = subprocess.list2cmdline([str(exe)])
    process, thread, pid, _ = win32process.CreateProcess(
        None, cmdline, None, None, False,
        win32con.CREATE_SUSPENDED | win32con.CREATE_UNICODE_ENVIRONMENT,
        env, str(exe.parent), win32process.STARTUPINFO())
    win32job.AssignProcessToJobObject(job, process)
    print(f"launched pid={pid} exe={exe.name} profile={profile}")

    session = frida.attach(pid)
    done = {"hit": False, "last": None}

    def on_msg(msg, _data):
        if msg["type"] != "send":
            print("FRIDA_ERR", msg)
            return
        p = msg["payload"]
        if p.get("kind") == "globals":
            print(json.dumps(p, ensure_ascii=False))
            done["last"] = p
        elif p.get("kind") == "done":
            done["hit"] = True
        elif p.get("kind") == "err":
            print("JS_ERR", p)

    script = session.create_script(JS.replace("CANDIDATES", json.dumps(CANDIDATES)))
    script.on("message", on_msg)
    script.load()
    win32process.ResumeThread(thread)

    t0 = time.monotonic()
    import win32gui
    while not done["hit"] and time.monotonic() - t0 < args.timeout:
        time.sleep(0.25)
        if int(time.monotonic() - t0) % 10 == 0:
            alive = win32process.GetExitCodeProcess(process) == win32con.STILL_ACTIVE
            titles = []
            def cb(h, _):
                try:
                    _, wp = win32process.GetWindowThreadProcessId(h)
                    if wp == pid and win32gui.IsWindowVisible(h):
                        titles.append(win32gui.GetWindowText(h))
                except Exception:
                    pass
            win32gui.EnumWindows(cb, None)
            print(f'  t={time.monotonic()-t0:.0f}s alive={alive} windows={titles}')
    print(f"elapsed={time.monotonic()-t0:.1f}s hit={done['hit']}")
    if not done["hit"]:
        print("last state:", json.dumps(done["last"], ensure_ascii=False))
    try:
        session.detach()
    except Exception:
        pass
    try:
        win32process.TerminateProcess(process, 0)
    except Exception:
        pass
    return 0 if done["hit"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
