#!/usr/bin/env python3
"""Read-only live checks for T34-06 anchors; no writes/debugger/dumps."""
import argparse, json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BROKER = ROOT / "scripts" / "t25_live_broker.py"

def read(pid, rva, size):
    p = subprocess.run([sys.executable, str(BROKER), "--pid", str(pid), "read-rva", hex(rva), str(size)],
                       check=True, capture_output=True, text=True)
    return json.loads(p.stdout)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pid", type=int, default=29412)
    ap.add_argument("--out", default=str(Path(__file__).with_name("verify_result.json")))
    a = ap.parse_args()
    checks = []
    from reimpl_ai_squad_building import enabled_enum_values, aggregate_predicate
    expected = [6, 7, 8, 10, 11, 13, 27, 33, 34, 53, 54, 55, 66, 67]
    got = enabled_enum_values()
    checks.append({"name": "binary-derived mask enumeration and Python replica", "pass": got == expected and len(got) == 14, "values": got})
    checks.append({"name": "replica aggregate return branches", "pass": aggregate_predicate({}) == 2 and aggregate_predicate({expected[0]: 2}) == 1})
    for label, rva in [("FINANCE_MANAGER global slot", 0x587C600), ("TRANSFER_MANAGER global slot", 0x586CA40)]:
        x = read(a.pid, rva, 8)
        ptr = int.from_bytes(bytes.fromhex(x["hex"]), "little")
        checks.append({"name": label, "pass": ptr != 0, "rva": hex(rva), "value": hex(ptr), "pid": x["pid"], "module_base": x["module_base"]})
    x = read(a.pid, 0x58268E0, 4)
    date = int.from_bytes(bytes.fromhex(x["hex"]), "little")
    checks.append({"name": "current_date readable (expected 2027-d305 = 0x07eb0131)", "pass": date == 0x07eb0131, "rva": "0x58268e0", "value": hex(date), "pid": x["pid"]})
    result = {"all_pass": all(c["pass"] for c in checks), "checks": checks,
              "summary": {"total": len(checks), "passed": sum(c["pass"] for c in checks), "failed": sum(not c["pass"] for c in checks)},
              "scope": "Pointer/date liveness only; does not validate undocumented AI or insolvency rules."}
    Path(a.out).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0 if result["all_pass"] else 1
if __name__ == "__main__": raise SystemExit(main())
