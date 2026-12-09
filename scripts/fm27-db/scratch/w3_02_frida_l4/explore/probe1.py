"""Full-hook plain-spawn probe (no token restriction), for timeline discovery."""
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
from w3_02_runtime import JS  # noqa: E402

import frida  # noqa: E402
import win32con  # noqa: E402
import win32event  # noqa: E402
import win32process  # noqa: E402


def main():
    timeout = float(sys.argv[1]) if len(sys.argv) > 1 else 45.0
    redirect = "--redirect" in sys.argv
    argv_extra = [a for a in sys.argv[2:] if not a.startswith("--")]
    work = cfg.SCRATCH_DIR / "w3_02_frida_l4" / "explore"
    work.mkdir(parents=True, exist_ok=True)
    profile = work / f"profile_{int(time.time())}"
    for sub in ("AppData/Roaming", "AppData/Local", "Temp", "Documents"):
        (profile / sub).mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    for k in ("APPDATA", "LOCALAPPDATA", "TEMP", "TMP", "USERPROFILE", "HOME"):
        env[k] = str(profile)
    env["HOMEDRIVE"], env["HOMEPATH"] = profile.drive, str(profile)[2:]

    cwd = str(cfg.EDITOR_EXE.parent)
    redirects = []
    if redirect:
        mutated = cfg.SCRATCH_DIR / "w3_02_frida_l4" / "mutated_db"
        for name in ("server_db", "client_db"):
            redirects.append((str(cfg.DB_DIR / f"{name}.dat"), str(mutated / f"{name}.dat")))

    events = []
    proc = thread = session = None
    try:
        proc, thread, pid, _ = win32process.CreateProcess(
            None, subprocess.list2cmdline([str(cfg.EDITOR_EXE), *argv_extra]), None, None, False,
            win32con.CREATE_SUSPENDED | win32con.CREATE_UNICODE_ENVIRONMENT,
            env, cwd, win32process.STARTUPINFO())
        print(f"pid={pid} redirect={redirect}", flush=True)
        session = frida.attach(pid)
        ready = threading.Event()
        start = time.monotonic()

        def on_msg(msg, _data):
            item = msg["payload"] if msg["type"] == "send" else {"kind": "frida_error", "message": msg}
            item["t"] = round(time.monotonic() - start, 2)
            events.append(item)
            if item.get("kind") == "hooks_ready":
                ready.set()

        script = session.create_script(JS.replace("OPTIONS", json.dumps({"redirects": redirects, "cwd": cwd})))
        script.on("message", on_msg)
        script.load()
        if not ready.wait(5):
            print("HOOKS NOT READY", flush=True)
        win32process.ResumeThread(thread)
        alive = win32event.WaitForSingleObject(proc, int(timeout * 1000)) != 0
        print(f"alive={alive} elapsed={time.monotonic()-start:.1f}", flush=True)
        if not alive:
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

    out = work / ("probe1_redirect.json" if redirect else "probe1.json")
    out.write_text(json.dumps({"argv": argv_extra, "redirect": redirect, "events": events},
                              indent=1, ensure_ascii=False), encoding="utf-8")
    kinds = {}
    for e in events:
        kinds[e.get("kind")] = kinds.get(e.get("kind"), 0) + 1
    print("kinds:", json.dumps(kinds, sort_keys=True))
    print("\n-- file opens (.dat) --")
    for e in events:
        if e.get("kind") == "file_open" and e["path"].lower().endswith(".dat"):
            print(f"  {e['t']:7.2f} {'REDIR' if e['redirect'] else 'stock'} {'OK' if e['valid'] else 'ERR'} "
                  f"{Path(e['path']).name}")
    print("\n-- load_database windows --")
    for e in events:
        if e.get("kind", "").startswith(("load_database", "load_default", "process_command")):
            print(f"  {e['t']:7.2f} {e['kind']} ret={e.get('return_low_byte')}")
    print("\n-- log strings (last 40) --")
    for e in [x for x in events if x.get("kind") == "log_string"][-40:]:
        print(f"  {e['t']:7.2f} caller={e.get('caller')} {e['text'][:150]!r}")
    print("\n-- slot17 tables --")
    for e in [x for x in events if x.get("kind") == "slot17_table_start"][:40]:
        print(f"  {e['t']:7.2f} table={e['table']} ord={e['ordinal']} obj={e['object']}")
    rb = [x for x in events if x.get("kind") in ("club_name_readback", "readback_error", "slot2_sample")]
    print(f"\n-- readbacks ({len(rb)}) --")
    for e in rb[:20]:
        print("  ", json.dumps(e, ensure_ascii=False)[:200])


if __name__ == "__main__":
    main()
