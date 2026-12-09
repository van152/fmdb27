#!/usr/bin/env python3
"""Session 1 FM27 launcher + Frida probe + direct save-load check."""
import json
import pathlib
import subprocess
import sys
import time
import traceback

import frida
import psutil
import os

OUT = pathlib.Path(os.environ.get("FM_WORK_ROOT", ".") + "/" + "fm_dynamic_captures" + "/" + "probe_test.json")
OUT.parent.mkdir(parents=True, exist_ok=True)


def main():
    try:
        fms = [
            p
            for p in psutil.process_iter(["pid", "name"])
            if p.info["name"] and p.info["name"].lower() == "fm.exe"
        ]
        if fms:
            pid = fms[0].pid
            t0 = time.time()
            launched = False
        else:
            t0 = time.time()
            args = [os.environ.get("FM27_GAME_DIR", ".") + "/" + "fm27" + "/" + "fm.exe"]
            if len(sys.argv) > 1:
                args.extend(sys.argv[1:])
            proc_sub = subprocess.Popen(args, cwd=os.environ.get("FM27_GAME_DIR", ".") + "/" + "fm27")
            pid = proc_sub.pid
            launched = True

        loaded = False
        while time.time() - t0 < 45:
            time.sleep(1)
            try:
                proc = psutil.Process(pid)
                mods = [
                    pathlib.Path(m.path).name.lower()
                    for m in proc.memory_maps()
                    if m.path
                ]
                if "game_plugin.dll" in mods:
                    loaded = True
                    break
            except Exception:
                pass

        if not loaded:
            OUT.write_text(
                json.dumps({"ok": False, "err": "game_plugin.dll timeout", "pid": pid}),
                encoding="utf-8",
            )
            sys.exit(1)

        time.sleep(4)
        t1 = time.time()
        dev = frida.get_local_device()
        sess = dev.attach(pid)
        sc = sess.create_script(
            """
            rpc.exports = {
              info: function () {
                return Process.enumerateModules()
                  .filter(m => /game_plugin|GameAssembly|fm\\.exe/i.test(m.name))
                  .map(m => ({name: m.name, base: m.base.toString(), size: m.size}));
              }
            };
            """
        )
        sc.load()
        info = sc.exports_sync.info()
        sc.unload()
        sess.detach()

        OUT.write_text(
            json.dumps(
                {
                    "ok": True,
                    "pid": pid,
                    "launched": launched,
                    "boot_s": round(time.time() - t0, 2),
                    "frida_s": round(time.time() - t1, 2),
                    "ram_mb": round(psutil.Process(pid).memory_info().rss / 1048576, 1),
                    "modules": info,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
    except Exception as e:
        OUT.write_text(
            json.dumps(
                {"ok": False, "err": str(e), "tb": traceback.format_exc()}, indent=2
            ),
            encoding="utf-8",
        )


if __name__ == "__main__":
    main()
