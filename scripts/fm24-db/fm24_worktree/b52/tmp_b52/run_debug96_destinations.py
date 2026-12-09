from __future__ import annotations
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
source = json.loads((ROOT / "tmp_b52" / "debug96_disasm.json").read_text(encoding="utf-8"))
targets = sorted({int(row["instructions"][0]["op_str"], 16)
                  for row in source["rows"]
                  if row["instructions"] and row["instructions"][0]["mnemonic"] == "jmp"
                  and row["instructions"][0]["op_str"].startswith("0x")})
out = ROOT / "reports" / "editor_gen" / "b52_evidence" / "debug96_destinations_ida.json"
cmd = [sys.executable, str(ROOT / "scripts" / "b52_vtable_ida.py"), "--json", str(out)]
for target in targets:
    cmd.extend(["--extra-va", hex(target)])
env = os.environ.copy()
env["IDADIR"] = r"<ida-root> Professional 9.4"
env["PYTHONPATH"] = r"<ida-root> Professional 9.4\idalib\python"
print("targets", len(targets), "command", cmd[:5], "...", flush=True)
raise SystemExit(subprocess.run(cmd, cwd=ROOT, env=env, check=False).returncode)
