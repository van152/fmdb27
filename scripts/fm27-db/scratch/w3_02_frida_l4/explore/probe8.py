"""Probe 8: find CLUB objects by vtable scan; inspect string pool layout."""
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
send({k:'ready', base:String(m.base)});
rpc.exports = {
  findObjects(limit) {
    const vt = va(0x1d09cf8);
    const pat = [];
    const bytes = new Uint8Array(vt.toRanges ? [] : []);
    const hex = vt.toString().replace('0x','').padStart(16, '0');
    for (let i = 14; i >= 0; i -= 2) pat.push(hex.substr(i, 2));
    const pattern = pat.join(' ');
    const out = [];
    for (const rg of Process.enumerateRanges('rw-')) {
      if (out.length >= limit) break;
      let hits = [];
      try { hits = Memory.scanSync(rg.base, rg.size, pattern); } catch (e) { continue; }
      for (const h of hits) {
        if (out.length >= limit) break;
        let dbid = null, uid = null, idx = null;
        try { idx = h.address.add(8).readU32(); } catch (e) {}
        try { dbid = h.address.add(0x10).readU32(); } catch (e) {}
        try { uid = h.address.add(0x14).readU32(); } catch (e) {}
        out.push({addr:String(h.address), idx, dbid, uid});
      }
    }
    return out;
  },
  around(addr, before, after) {
    const a = ptr(addr).sub(before);
    return hexdump(a, {length:before + after, ansi:false});
  },
  scanOne(text, maxHits) {
    const pat = [];
    for (let i = 0; i < text.length; i++) pat.push(text.charCodeAt(i).toString(16).padStart(2,'0'));
    const p = pat.join(' '), out = [];
    for (const rg of Process.enumerateRanges('r--')) {
      if (out.length >= maxHits) break;
      try { Memory.scanSync(rg.base, rg.size, p).forEach(h => out.push(String(h.address))); } catch (e) {}
    }
    return out;
  },
  dump(a, n) { return hexdump(ptr(a), {length:n, ansi:false}); }
};
'''


def main():
    timeout = float(sys.argv[1]) if len(sys.argv) > 1 else 60.0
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
        objs = script.exports_sync.find_objects(4000)
        print("CLUB-like objects found:", len(objs))
        print("first 3:", objs[:3])
        ids = sorted({o["dbid"] for o in objs if o["dbid"] is not None})
        print("dbid range sample:", ids[:10], "...", ids[-5:] if ids else None)
        tgt = [o for o in objs if o["dbid"] == 680]
        print("objects with dbid=680:", tgt[:3])
        if tgt:
            print(script.exports_sync.dump(tgt[0]["addr"], 0x170))
        hits = script.exports_sync.scan_one("Manchester United", 3)
        print("pool hits:", hits)
        for h in hits[:2]:
            print("---- around", h)
            print(script.exports_sync.around(int(h, 16), 32, 48))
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
