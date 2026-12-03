#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Wait for fm.exe to appear, then immediately snapshot private+mapped memory.

Used because fm.exe (Denuvo title) is started/stopped externally; we must grab the
snapshot the moment the process exists. Read-only: only OpenProcess +
ReadProcessMemory + VirtualQueryEx, never WriteProcessMemory.

  py -V:3.12 -B scripts/t23a_watch_dump.py --timeout 7200
"""

import argparse
import json
import os
import sys
import time

ROOT = r"<BYOG_PATH>"
sys.path.insert(0, os.path.join(ROOT, "lib"))
import live_mem as lm  # noqa: E402

DUMPDIR = os.path.join(ROOT, "runtime", "dump_fm")
ANCHORS = os.path.join(ROOT, "runtime", "anchors_fm.json")
LOGFILE = os.path.join(ROOT, "logs", "t23a_watch.log")


def log(m):
    line = "[%s] %s" % (time.strftime("%H:%M:%S"), m)
    print(line, flush=True)
    os.makedirs(os.path.dirname(LOGFILE), exist_ok=True)
    with open(LOGFILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--timeout", type=int, default=7200)
    ap.add_argument("--interval", type=float, default=1.0)
    a = ap.parse_args()

    log("watcher start, waiting up to %ds for fm.exe" % a.timeout)
    t0 = time.time()
    proc = None
    while time.time() - t0 < a.timeout:
        try:
            proc = lm.Proc.by_name("fm.exe")
            break
        except LookupError:
            time.sleep(a.interval)
    if proc is None:
        log("timeout: fm.exe never appeared")
        return 1

    log("fm.exe appeared pid=%d -> dumping immediately" % proc.pid)
    # wait a moment for the DB to finish loading (memory still growing)
    last = -1
    for _ in range(60):
        st = proc.region_stats()
        cur = sum(st.values())
        log("  committed %.0f MB" % (cur / 1e6))
        if cur == last:
            break
        last = cur
        time.sleep(2.0)

    t = time.time()
    idx = proc.dump_to(DUMPDIR, min_size=0x1000, max_region=0x40000000,
                       types=(lm.MEM_PRIVATE, lm.MEM_MAPPED),
                       log=lambda m: log("dump " + str(m).strip()))
    di = json.load(open(idx, encoding="utf-8"))
    log("DUMP DONE pid=%d regions=%d bytes=%.1f MB in %.1fs"
        % (proc.pid, len(di["regions"]), di["total_bytes"] / 1e6, time.time() - t))
    proc.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
