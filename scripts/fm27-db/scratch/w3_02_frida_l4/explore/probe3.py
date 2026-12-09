"""Probe 3: redirect + sentinel scan + CLUB object dump."""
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
const counts = Object.create(null), objects = [], files = [], allFiles = [];
let sentinelStrings = 0, factoryCalls = 0;

function send_(o) { send(o); }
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
      const k = key(p);
      const abs = /^(?:[a-z]:|\\)/.test(k) ? k : key(opt.cwd) + '\\' + k;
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
      else allFiles.push(this.i);
    }
  });
}
send_({k:'hooks', base:String(m.base), delta:String(m.base.sub('0x140000000'))});

Interceptor.attach(va(0x6fcab0), {
  onEnter(args) { this.t = args[0].toUInt32(); this.f = args[1].toUInt32() & 255; },
  onLeave(ret) {
    factoryCalls++;
    const rec = counts[this.t] || (counts[this.t] = {n:0});
    rec.n++;
    if (this.t === 3 && !ret.isNull() && objects.length < 400) objects.push(String(ret));
  }
});

Interceptor.attach(va(0x5f0670), {
  onEnter(args) {
    if (args[1].isNull()) return;
    let t; try { t = args[1].readCString(); } catch (e) { return; }
    if (t && t.indexOf(opt.sentinel) >= 0) {
      sentinelStrings++;
      if (sentinelStrings <= 20) send_({k:'sentinel_string', text:t.slice(0,120), caller:String(this.returnAddress.sub(m.base))});
    }
  }
});

Interceptor.attach(va(0x1dbc80), {
  onEnter() { send_({k:'load_enter'}); },
  onLeave(r) { send_({k:'load_leave', ok:(r.toUInt32() & 255) !== 0}); }
});

rpc.exports = {
  census() { return {factoryCalls, counts, objects, files, allFiles, sentinelStrings}; },
  scan() {
    const pat = [];
    for (let i = 0; i < opt.sentinel.length; i++) pat.push(opt.sentinel.charCodeAt(i).toString(16).padStart(2,'0'));
    const pattern = pat.join(' ');
    const hits = [];
    for (const rg of Process.enumerateRanges('r--')) {
      if (hits.length >= 8) break;
      try { Memory.scanSync(rg.base, rg.size, pattern).forEach(r => hits.push(String(r.address))); } catch (e) {}
    }
    let modBase = String(m.base);
    let vt = String(va(0x1d09cf8));
    const owners = [];
    const target = hits.map(h => ptr(h).sub(4));
    for (const rg of Process.enumerateRanges('r--')) {
      if (owners.length >= 8) break;
      if (rg.size > 0x40000000) continue;
      try {
        for (const t of target) {
          const found = Memory.scanSync(rg.base, rg.size, t.toMatchPattern());
          for (const f of found) {
            const slot = f.address;
            const back = slot.sub(0x170);
            // slide a window: does any qword within +-0x170 equal the CLUB vtable?
            for (let d = 0; d <= 0x170; d += 8) {
              const o = slot.sub(d);
              if (o.readPointer().equals(va(0x1d09cf8))) owners.push({object:String(o), field:String(slot), slot_minus_object:d});
            }
          }
        }
      } catch (e) {}
    }
    return {hits, owners, base:modBase, vtable:vt};
  },
  dump(addr, size) { return hexdump(ptr(addr), {length:size, ansi:false}); },
  readPtr(addr, off) { return String(ptr(addr).add(off).readPointer()); }
};
'''


def main():
    timeout = float(sys.argv[1]) if len(sys.argv) > 1 else 60.0
    work = cfg.SCRATCH_DIR / "w3_02_frida_l4" / "explore"
    work.mkdir(parents=True, exist_ok=True)
    profile = work / f"profile_{int(time.time())}"
    for sub in ("AppData/Roaming", "AppData/Local", "Temp", "Documents"):
        (profile / sub).mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    for k in ("APPDATA", "LOCALAPPDATA", "TEMP", "TMP", "USERPROFILE", "HOME"):
        env[k] = str(profile)
    env["HOMEDRIVE"], env["HOMEPATH"] = profile.drive, str(profile)[2:]

    mut = Path(os.environ.get("FM27_MUT", str(cfg.SCRATCH_DIR / "w3_02_frida_l4" / "mutated_db_mu")))
    editor_db = cfg.EDITOR_DIR / "shared" / "data" / "database" / "db" / "2700" / "2700_fm"
    redirects = []
    for n in ("server", "client"):
        copy = str(mut / f"{n}_db.dat")
        redirects.append((str(editor_db / f"{n}_db.dat"), copy))
        redirects.append((str(cfg.DB_DIR / f"{n}_db.dat"), copy))

    proc = thread = session = script = None
    events = []
    try:
        proc, thread, pid, _ = win32process.CreateProcess(
            None, subprocess.list2cmdline([str(cfg.EDITOR_EXE)]), None, None, False,
            win32con.CREATE_SUSPENDED | win32con.CREATE_UNICODE_ENVIRONMENT,
            env, str(cfg.EDITOR_EXE.parent), win32process.STARTUPINFO())
        print(f"pid={pid}", flush=True)
        session = frida.attach(pid)
        ready = threading.Event()

        def on_msg(msg, _d):
            it = msg["payload"] if msg["type"] == "send" else {"k": "frida_error", "m": str(msg)[:300]}
            if it.get("k") == "hooks":
                ready.set()
            events.append(it)

        script = session.create_script(JS.replace("OPTIONS", json.dumps(
            {"redirects": redirects, "cwd": str(cfg.EDITOR_EXE.parent), "sentinel": SENTINEL})))
        script.on("message", on_msg)
        script.load()
        ready.wait(5)
        win32process.ResumeThread(thread)
        t0 = time.monotonic()
        win32event.WaitForSingleObject(proc, int(timeout * 1000))
        print(f"elapsed={time.monotonic()-t0:.1f}s", flush=True)
        c = script.exports_sync.census()
        cnt = {int(k): v["n"] for k, v in c["counts"].items()}
        print("factoryCalls", c["factoryCalls"], "case3", cnt.get(3))
        print("sentinelStrings", c["sentinelStrings"])
        for e in events:
            if e.get("k") == "sentinel_string":
                print("  STR", e["caller"], repr(e["text"]))
        print("all .dat opens:", len(c["allFiles"]))
        for f in c["allFiles"]:
            print("   open", f["valid"], Path(f["p"]).name)
        print("redirect hits:")
        for f in c["files"]:
            print("   ", f["valid"], Path(f["p"]).name, "->", Path(f["redirect"]).name if f["redirect"] else "-")
        print("scan...", flush=True)
        sc = script.exports_sync.scan()
        print("sentinel addrs:", sc["hits"])
        print("owners:", sc["owners"])
        dumps = {}
        for o in c["objects"][:3]:
            dumps[o] = script.exports_sync.dump(o, 0x170)
        for o in sc["owners"][:3]:
            dumps[o["object"]] = script.exports_sync.dump(o["object"], 0x170)
        (work / "probe3.json").write_text(json.dumps(
            {"census": c, "scan": sc, "dumps": dumps, "events": events[:200]},
            indent=1, ensure_ascii=False), encoding="utf-8")
        print("saved probe3.json")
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
