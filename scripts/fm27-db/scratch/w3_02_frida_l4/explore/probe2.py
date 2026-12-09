"""Probe 2: unfiltered factory census + sentinel memory scan + redirect."""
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

SENTINEL = "FM27_L4_VERIFIED_CLUB"

JS = r'''
const opt = OPTIONS;
const m = Process.getModuleByName('editor.exe');
const va = r => m.base.add(r);
const counts = Object.create(null), objects = [], files = [];
const sentinel = opt.sentinel;
let logHits = 0;

function send_(o) { send(o); }

// ---- file redirect ----
function pathKey(s) { return s.replace(/^\\\\\?\\/, '').replace(/\//g, '\\').toLowerCase(); }
const copies = Object.create(null);
for (const [o, c] of opt.redirects) copies[pathKey(o)] = c;
const installed = [];
for (const mod of ['kernelbase.dll', 'kernel32.dll']) {
  const a = Module.findExportByName(mod, 'CreateFileW');
  if (a === null || installed.some(x => x.equals(a))) continue;
  installed.push(a);
  Interceptor.attach(a, {
    onEnter(args) {
      if (args[0].isNull()) return;
      let p; try { p = args[0].readUtf16String(); } catch (e) { return; }
      if (!/\.dat$/i.test(p)) return;
      const acc = args[1].toUInt32(), disp = args[4].toUInt32();
      const key = pathKey(p);
      const abs = /^(?:[a-z]:|\\)/.test(key) ? key : pathKey(opt.cwd) + '\\' + key;
      const ro = (acc & ~0x801200a9) === 0 && disp === 3 && (args[5].toUInt32() & 0x04000000) === 0;
      const c = ro ? copies[abs] : undefined;
      this.i = {k:'file', p, acc, disp, redirect:c || null};
      if (c) { this.buf = Memory.allocUtf16String(c); args[0] = this.buf; }
    },
    onLeave(ret) {
      if (!this.i) return;
      const ok = !ret.isNull() && ret.toUInt32() !== 0xffffffff;
      this.i.valid = ok; this.i.handle = String(ret);
      if (this.i.redirect || !ok) files.push(this.i);
    }
  });
}
if (!installed.length) throw new Error('no CreateFileW');
send_({k:'hooks', base:String(m.base), delta:String(m.base.sub('0x140000000'))});

// ---- factory census (all cases) ----
let factoryCalls = 0;
Interceptor.attach(va(0x6fcab0), {
  onEnter(args) { this.t = args[0].toUInt32(); this.f = args[1].toUInt32() & 255; },
  onLeave(ret) {
    factoryCalls++;
    const key = this.t;
    const rec = counts[key] || (counts[key] = {n:0});
    rec.n++;
    if (!ret.isNull() && this.t === 3 && objects.length < 200) {
      // sample CLUB objects with their provisional name slot
      let name = null;
      try {
        const h = ret.add(0xc0).readPointer();
        if (!h.isNull()) {
          const len = h.readU32();
          if (len > 0 && len <= 512) {
            const s = h.add(4).readUtf8String(len);
            name = s;
          }
        }
      } catch (e) {}
      objects.push({object:String(ret), name, ordinal: rec.n});
    }
  }
});

// ---- string constructor: only interesting strings ----
Interceptor.attach(va(0x5f0670), {
  onEnter(args) {
    if (args[1].isNull()) return;
    let t; try { t = args[1].readCString(); } catch (e) { return; }
    if (!t) return;
    if (t.indexOf(sentinel) >= 0 || /FM27|VERIFIED/i.test(t)) {
      logHits++;
      if (logHits <= 40) send_({k:'sentinel_string', text:t.slice(0,200), caller:String(this.returnAddress.sub(m.base))});
    }
  }
});

// ---- load_database window ----
Interceptor.attach(va(0x1dbc80), {
  onEnter() { send_({k:'load_enter'}); },
  onLeave(r) { send_({k:'load_leave', ok:(r.toUInt32() & 255) !== 0}); }
});

rpc.exports = {
  census() { return {factoryCalls, counts, objects, files, logHits}; },
  scan() {
    const pat = [];
    for (let i = 0; i < sentinel.length; i++) pat.push(sentinel.charCodeAt(i).toString(16).padStart(2,'0'));
    const pattern = pat.join(' ');
    const hits = [];
    const ranges = Process.enumerateRanges('r--');
    for (const rg of ranges) {
      if (hits.length >= 20) break;
      try {
        Memory.scanSync(rg.base, rg.size, pattern).forEach(r => hits.push(String(r.address)));
      } catch (e) {}
    }
    return {hits, ranges: ranges.length};
  }
};
'''


def main():
    timeout = float(sys.argv[1]) if len(sys.argv) > 1 else 60.0
    redirect = "--redirect" in sys.argv
    work = cfg.SCRATCH_DIR / "w3_02_frida_l4" / "explore"
    work.mkdir(parents=True, exist_ok=True)
    profile = work / f"profile_{int(time.time())}"
    for sub in ("AppData/Roaming", "AppData/Local", "Temp", "Documents"):
        (profile / sub).mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    for k in ("APPDATA", "LOCALAPPDATA", "TEMP", "TMP", "USERPROFILE", "HOME"):
        env[k] = str(profile)
    env["HOMEDRIVE"], env["HOMEPATH"] = profile.drive, str(profile)[2:]

    redirects = []
    if redirect:
        mut = cfg.SCRATCH_DIR / "w3_02_frida_l4" / "mutated_db"
        for n in ("server_db", "client_db"):
            redirects.append((str(cfg.DB_DIR / f"{n}.dat"), str(mut / f"{n}.dat")))

    events, proc, thread, session, script = [], None, None, None, None
    try:
        proc, thread, pid, _ = win32process.CreateProcess(
            None, subprocess.list2cmdline([str(cfg.EDITOR_EXE)]), None, None, False,
            win32con.CREATE_SUSPENDED | win32con.CREATE_UNICODE_ENVIRONMENT,
            env, str(cfg.EDITOR_EXE.parent), win32process.STARTUPINFO())
        print(f"pid={pid} redirect={redirect}", flush=True)
        session = frida.attach(pid)
        ready = threading.Event()

        def on_msg(msg, _d):
            item = msg["payload"] if msg["type"] == "send" else {"k": "frida_error", "message": str(msg)[:400]}
            if item.get("k") == "hooks":
                ready.set()
            events.append(item)

        script = session.create_script(JS.replace("OPTIONS", json.dumps(
            {"redirects": redirects, "cwd": str(cfg.EDITOR_EXE.parent), "sentinel": SENTINEL})))
        script.on("message", on_msg)
        script.load()
        ready.wait(5)
        win32process.ResumeThread(thread)
        t0 = time.monotonic()
        win32event.WaitForSingleObject(proc, int(timeout * 1000))
        print(f"elapsed={time.monotonic()-t0:.1f}s", flush=True)
        census = script.exports_sync.census()
        print("factory calls:", census["factoryCalls"])
        print("cases:", sorted(int(k) for k in census["counts"])[:25], "count:", len(census["counts"]))
        print("case3 count:", census["counts"].get("3"))
        print("sample case3 objects:", len(census["objects"]))
        for o in census["objects"][:8]:
            print("   ", o)
        print("sentinel log hits:", census["logHits"])
        for e in events:
            if e.get("k") == "sentinel_string":
                print("   STR", e["caller"], repr(e["text"][:80]))
        print("redirect files:", len([f for f in census["files"] if f.get("redirect")]))
        for f in census["files"]:
            print("   FILE", "REDIR" if f.get("redirect") else "ERR", f["valid"], Path(f["p"]).name)
        print("scanning memory for sentinel...", flush=True)
        sc = script.exports_sync.scan()
        print("scan hits:", sc["hits"], "ranges:", sc["ranges"])
        out = work / ("probe2_redirect.json" if redirect else "probe2.json")
        out.write_text(json.dumps({"redirect": redirect, "census": census, "scan": sc,
                                   "events": events[:400]}, indent=1, ensure_ascii=False), encoding="utf-8")
        print("saved", out)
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
