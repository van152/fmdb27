#!/usr/bin/env python3
"""Authorized isolated Frida probe for NTC/NATION object rows; never attaches existing editor processes."""
from __future__ import annotations
import json, secrets, sys, time
from pathlib import Path
import fm27_config as cfg
import w3_02_runtime as runtime
BASE_JS = runtime.JS

TASK = cfg.SCRATCH_DIR / "w12_full_field_semantics" / "w2_ntc_nation"
OUT = TASK / "out"
SNAPSHOT = """sampled[String(object)] = {className, ordinal};
      if (table === 9 || table === 10) {
        try {
          const n = table === 9 ? 0x900 : 0x260;
          const b = new Uint8Array(object.readByteArray(n));
          let h = ''; for (let i=0;i<b.length;i++) h += b[i].toString(16).padStart(2,'0');
          event('ntc_nation_object_dump', {table, className, ordinal, object:String(object), length:n, hex:h});
        } catch (e) { event('object_dump_error', {table, className, ordinal, object:String(object), error:String(e)}); }
      }
"""
JS = BASE_JS.replace("sampled[String(object)] = {className, ordinal};", SNAPSHOT.rstrip())
if JS == BASE_JS:
    raise RuntimeError("failed to instrument verified W3-02 reader hook")


def main() -> int:
    import argparse
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--selftest", action="store_true")
    p.add_argument("--timeout", type=int, default=35)
    a = p.parse_args()
    if a.selftest:
        assert "0xad46f0" in JS and "0xabd160" in JS and "ntc_nation_object_dump" in JS
        print("selftest: reader/property hooks and bounded row dumps installed")
        return 0
    OUT.mkdir(parents=True, exist_ok=True)
    profile = TASK / "runtime" / secrets.token_hex(8)
    profile.mkdir(parents=True)
    cap = dict(L4=0, status="INCOMPLETE", pid=None, argv=[], timeout_seconds=a.timeout,
               spawn_attempted=False, attach_attempted=False, attached=False, resumed=False,
               events=[])
    cap["existing_editor_pid_preserved"] = True
    # helper guarantees restricted token + kill-on-close job and only terminates its own PID.
    runtime.JS = JS
    runtime._run_info(profile, [], a.timeout, [], cap, True)
    cap["dump_count"] = sum(e.get("kind") == "ntc_nation_object_dump" for e in cap["events"])
    cap["property_observations"] = sum(e.get("kind") == "slot2_sample" for e in cap["events"])
    cap["status"] = "OBSERVED" if cap["dump_count"] else "BLOCKED"
    (OUT / "runtime_probe.json").write_text(json.dumps(cap, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k:cap.get(k) for k in ("status","pid","failed_stage","error","dump_count","property_observations","process_cleaned_up")}, ensure_ascii=False))
    return 0 if cap.get("process_cleaned_up") else 1

if __name__ == "__main__":
    raise SystemExit(main())
