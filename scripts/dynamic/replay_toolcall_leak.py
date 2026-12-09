#!/usr/bin/env python3
"""Extract and replay a leaked ```tool_call (write or bash) from a Pi session .jsonl."""
from __future__ import annotations

import json
import pathlib
import re
import subprocess
import sys
import os


def main() -> int:
    track = sys.argv[1]
    wave = sys.argv[2] if len(sys.argv) > 2 else "wave5"
    root = pathlib.Path(os.environ.get("FM_DYNAMIC_ROOT", "."))
    sess_dir = root / "sessions" / wave / track
    work_dir = root / wave / track
    files = sorted(sess_dir.glob("*.jsonl"), key=lambda p: p.stat().st_mtime)
    if not files:
        print("No session files found")
        return 1
    lines = files[-1].read_text(encoding="utf-8").splitlines()
    # Scan last 6 assistant messages for leaked tool_call
    replayed = 0
    for raw in reversed(lines[-10:]):
        obj = json.loads(raw)
        if obj.get("message", {}).get("role") != "assistant":
            continue
        txt = "".join(c.get("text", "") for c in obj["message"].get("content", []) if c.get("type") == "text")
        m = re.search(r"```tool_call\s*(\{.*?\})\s*```", txt, re.S)
        if not m:
            continue
        call = json.loads(m.group(1))
        name = call.get("name")
        args = call.get("arguments", {})
        if name == "write":
            p = pathlib.Path(args["path"])
            if not p.is_absolute():
                p = root / p
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(args["content"], encoding="utf-8")
            print(f"Wrote {p} ({len(args['content'])} chars)")
            replayed += 1
            break
        elif name == "edit":
            p = pathlib.Path(args["path"])
            if not p.is_absolute():
                p = root / p
            cur = p.read_text(encoding="utf-8") if p.exists() else ""
            for e in args.get("edits", []):
                old = e.get("oldText", "")
                new = e.get("newText", "")
                if old and old in cur:
                    cur = cur.replace(old, new, 1)
                else:
                    cur += "\n" + new
            if "oldText" in args and "newText" in args:
                old, new = args["oldText"], args["newText"]
                cur = cur.replace(old, new, 1) if old in cur else cur + "\n" + new
            p.write_text(cur, encoding="utf-8")
            print(f"Edited {p} (now {len(cur)} chars)")
            replayed += 1
            break
        elif name == "bash":
            cmd = args["command"]
            pm = re.search(r"<<'?(?:PY|EOF|MD)'?\n(.*?)\n(?:PY|EOF|MD)", cmd, re.S)
            if pm:
                tm = re.search(r"tee\s+-a\s+(\S+)", cmd)
                if tm:
                    tp = work_dir / tm.group(1)
                    with tp.open("a", encoding="utf-8") as f:
                        f.write("\n" + pm.group(1) + "\n")
                    print(f"Appended {len(pm.group(1))} chars to {tp}")
                elif "REPORT.md" in cmd and "cat" in cmd.splitlines()[0]:
                    (work_dir / "REPORT.md").write_text(pm.group(1), encoding="utf-8")
                    print(f"Wrote REPORT.md ({len(pm.group(1))} chars)")
                else:
                    subprocess.run(["py", "-3.14", "-B", "-c", pm.group(1)], cwd=work_dir, check=True)
                    print("Executed heredoc PY block")
                replayed += 1
                break
    if not replayed:
        print("No leaked write/heredoc tool_call found in last 10 lines")
        return 2
    for v in sorted(work_dir.glob("verify_*.py")):
        r = subprocess.run(["py", "-3.14", "-B", v.name], cwd=work_dir, capture_output=True, text=True)
        print(v.name, "rc=", r.returncode, r.stdout.strip()[:250])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
