"""Probe 6: redirect to named-row mutant; live DBID lookup + sentinel scan."""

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



const GetFileSizeEx = new NativeFunction(Module.getExportByName('kernel32.dll', 'GetFileSizeEx'), 'int', ['pointer', 'pointer']);

function sizeOf(h) {

  try { const buf = Memory.alloc(8); return GetFileSizeEx(h, buf) ? buf.readU64().valueOf() : null; }

  catch (e) { return null; }

}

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

      const acc = args[1].toUInt32(), disp = args[4].toUInt32();

      const ro = (acc & ~0x801200a9) === 0 && disp === 3 && (args[5].toUInt32() & 0x04000000) === 0;

      const c = ro ? copies[abs] : undefined;

      this.i = {p, acc, redirect:c || null};

      if (c) { this.buf = Memory.allocUtf16String(c); args[0] = this.buf; }

    },

    onLeave(ret) {

      if (!this.i) return;

      this.i.valid = !ret.isNull() && ret.toUInt32() !== 0xffffffff;

      if (this.i.valid) this.i.size = sizeOf(ret);

      if (this.i.redirect || !this.i.valid) files.push(this.i);

    }

  });

  break;

}

Interceptor.attach(va(0x6fcab0), {

  onEnter(a) { this.t = a[0].toUInt32(); },

  onLeave(r) {

    factoryCalls++;

    const c = counts[this.t] || (counts[this.t] = {n:0}); c.n++;

    if (this.t === 3 && !r.isNull()) objects.push(r);

  }

});

send({k:'ready', base:String(m.base)});



rpc.exports = {

  census() { return {factoryCalls, counts, files, objects:objects.length}; },

  live(dbid) {

    const out = [];

    for (const o of objects) {

      try { if (o.add(0x10).readU32() === dbid) out.push(String(o)); } catch (e) {}

      if (out.length >= 4) break;

    }

    return out;

  },

  scan(patterns) {

    const ranges = Process.enumerateRanges('rw-').concat(Process.enumerateRanges('r--'));

    const res = {};

    for (const p of patterns) {

      const o = [];

      for (let i = 0; i < p.length; i++) o.push(p.charCodeAt(i).toString(16).padStart(2,'0'));

      const pat = o.join(' '), hits = [];

      for (const rg of ranges) {

        if (hits.length >= 8) break;

        try { Memory.scanSync(rg.base, rg.size, pat).forEach(h => hits.push(String(h.address))); } catch (e) {}

      }

      res[p] = hits;

    }

    return res;

  },

  dump(a, n) { return hexdump(ptr(a), {length:n, ansi:false}); },

  str(a, n) { try { return ptr(a).readUtf8String(n); } catch (e) { return null; } }

};

'''





def main():

    timeout = float(sys.argv[1]) if len(sys.argv) > 1 else 60.0

    mut_dir = cfg.SCRATCH_DIR / "w3_02_frida_l4" / "mutated_db_mu"

    work = cfg.SCRATCH_DIR / "w3_02_frida_l4" / "explore"

    profile = work / f"profile_{int(time.time())}"

    for sub in ("AppData/Roaming", "AppData/Local", "Temp", "Documents"):

        (profile / sub).mkdir(parents=True, exist_ok=True)

    env = dict(os.environ)

    for k in ("APPDATA", "LOCALAPPDATA", "TEMP", "TMP", "USERPROFILE", "HOME"):

        env[k] = str(profile)

    env["HOMEDRIVE"], env["HOMEPATH"] = profile.drive, str(profile)[2:]



    edb = cfg.EDITOR_DIR / "shared" / "data" / "database" / "db" / "2700" / "2700_fm"

    redirects = [(str(edb / f"{n}_db.dat"), str(mut_dir / f"{n}_db.dat")) for n in ("server", "client")]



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

        c = script.exports_sync.census()

        print("pid", pid, "factory", c["factoryCalls"], "case3",

              {int(k): v["n"] for k, v in c["counts"].items()}.get(3), flush=True)

        print("redirects:", [(Path(f["p"]).name, f["valid"], f.get("size")) for f in c["files"]])

        live = script.exports_sync.live(680)

        print("live CLUB dbid=680:", live)

        hits = script.exports_sync.scan(["VERIFIED", "FM27_L4", "L4_VERIFIED"])

        for p, h in hits.items():

            print(f"scan {p!r}: {len(h)} hits {h[:3]}")

            for a in h[:3]:

                print("   context:", repr(script.exports_sync.str(int(a, 16) - 24, 80)))

        if live:

            print(script.exports_sync.dump(live[0], 0x170))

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

