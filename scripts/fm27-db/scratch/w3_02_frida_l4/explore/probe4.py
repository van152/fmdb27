"""Probe 4: multi-pattern memory scan + locate CLUB by DBID."""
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
const objects = [], counts = Object.create(null), files = [];
let factoryCalls = 0;

function key(s) { return s.replace(/^\\\\\?\\/, '').replace(/\//g, '\\').toLowerCase(); }
const copies = Object.create(null);
for (const [o, c] of opt.redirects) copies[key(o)] = c;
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
      const k = key(p), abs = /^(?:[a-z]:|\\)/.test(k) ? k : key(opt.cwd) + '\\' + k;
      const ro = (acc & ~0x801200a9) === 0 && disp === 3 && (args[5].toUInt32() & 0x04000000) === 0;
      const c = ro ? copies[abs] : undefined;
      this.i = {p, redirect:c || null};
      if (c) { this.buf = Memory.allocUtf16String(c); args[0] = this.buf; }
    },
    onLeave(ret) {
      if (!this.i) return;
      this.i.valid = !ret.isNull() && ret.toUInt32() !== 0xffffffff;
      if (this.i.redirect || !this.i.valid) files.push(this.i);
    }
  });
}
send({k:'hooks', base:String(m.base)});

Interceptor.attach(va(0x6fcab0), {
  onEnter(a) { this.t = a[0].toUInt32(); },
  onLeave(ret) {
    factoryCalls++;
    const r = counts[this.t] || (counts[this.t] = {n:0}); r.n++;
    if (this.t === 3 && !ret.isNull() && objects.length < 600) {
      objects.push({a:String(ret), dbid: ret.add(0xc).readU32(), uid: ret.add(0x10).readU32()});
    }
  }
});

function mkpat(s) {
  const out = [];
  for (let i = 0; i < s.length; i++) out.push(s.charCodeAt(i).toString(16).padStart(2,'0'));
  return out.join(' ');
}
rpc.exports = {
  census() { return {factoryCalls, counts, objects, files}; },
  scan(patterns) {
    const res = {};
    const ranges = Process.enumerateRanges('r--');
    for (const p of patterns) {
      const hits = [];
      const pat = mkpat(p);
      for (const rg of ranges) {
        if (hits.length >= 6) break;
        try { Memory.scanSync(rg.base, rg.size, pat).forEach(r => hits.push(String(r.address))); } catch (e) {}
      }
      res[p] = hits;
    }
    return {patterns: res, ranges: ranges.length};
  },
  dump(addr, size) { return hexdump(ptr(addr), {length:size, ansi:false}); },
  findDbid(dbid) {
    const out = [];
    for (const o of objects) if (o.dbid === dbid) out.push(o);
    return out;
  }
};
'''


def main():
    timeout = float(sys.argv[1]) if len(sys.argv) > 1 else 60.0
    redirect = "--redirect" in sys.argv
    patterns = [a.split("=", 1)[1] for a in sys.argv if a.startswith("--scan=")]
    work = cfg.SCRATCH_DIR / "w3_02_frida_l4" / "explore"
    profile = work / f"profile_{int(time.time())}"
    for sub in ("AppData/Roaming", "AppData/Local", "Temp", "Documents"):
        (profile / sub).mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    for k in ("APPDATA", "LOCALAPPDATA", "TEMP", "TMP", "USERPROFILE", "HOME"):
        env[k] = str(profile)
    env["HOMEDRIVE"], env["HOMEPATH"] = profile.drive, str(profile)[2:]

    mut = cfg.SCRATCH_DIR / "w3_02_frida_l4" / "mutated_db"
    edb = cfg.EDITOR_DIR / "shared" / "data" / "database" / "db" / "2700" / "2700_fm"
    redirects = []
    if redirect:
        for n in ("server", "client"):
            redirects.append((str(edb / f"{n}_db.dat"), str(mut / f"{n}_db.dat")))

    proc = thread = session = script = None
    sc = None
    try:
        proc, thread, pid, _ = win32process.CreateProcess(
            None, subprocess.list2cmdline([str(cfg.EDITOR_EXE)]), None, None, False,
            win32con.CREATE_SUSPENDED | win32con.CREATE_UNICODE_ENVIRONMENT,
            env, str(cfg.EDITOR_EXE.parent), win32process.STARTUPINFO())
        session = frida.attach(pid)
        ready = threading.Event()
        script = session.create_script(JS.replace("OPTIONS", json.dumps(
            {"redirects": redirects, "cwd": str(cfg.EDITOR_EXE.parent)})))
        script.on("message", lambda m, d: ready.set() if m.get("payload", {}).get("k") == "hooks" else None)
        script.load()
        ready.wait(5)
        win32process.ResumeThread(thread)
        t0 = time.monotonic()
        win32event.WaitForSingleObject(proc, int(timeout * 1000))
        print(f"pid={pid} elapsed={time.monotonic()-t0:.1f}s redirect={redirect}", flush=True)
        c = script.exports_sync.census()
        cnt = {int(k): v["n"] for k, v in c["counts"].items()}
        print("factory", c["factoryCalls"], "case3", cnt.get(3))
        print("obj[0..2]", c["objects"][:3])
        print("redirects:", [(Path(f["p"]).name, f["valid"]) for f in c["files"]])
        if patterns:
            sc = script.exports_sync.scan(patterns)
            print("ranges", sc["ranges"])
            for p, h in sc["patterns"].items():
                print(f"scan {p!r} -> {len(h)} hits {h[:4]}")
                for a in h[:2]:
                    print("   ", script.exports_sync.dump(int(a, 16) - 16, 96).splitlines()[0])
        o57 = script.exports_sync.find_dbid(57)
        print("club dbid57 objects:", o57[:3])
        if o57:
            print(script.exports_sync.dump(o57[0]["a"], 0x170))
        out = work / "probe4.json"
        out.write_text(json.dumps({"redirect": redirect, "census": c,
                                   "scan": sc if patterns else None}, indent=1,
                                  ensure_ascii=False), encoding="utf-8")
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
