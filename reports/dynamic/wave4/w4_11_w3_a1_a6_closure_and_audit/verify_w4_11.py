#!/usr/bin/env python3
"""Wave 4-11 fail-closed audit wrapper. Run from any working directory."""
from __future__ import annotations
import hashlib
import json
import subprocess
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
A1 = ROOT / 'wave3/w3_a1_var_offside_penalty_stoppage'
A6 = ROOT / 'wave3/w3_a6_finance_ffp_dynamic_rep_46day'
CAP_W4 = ROOT / 'captures/wave4_fm27'

def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()

def main() -> int:
    blockers = []
    dll = ROOT/'bin/game_plugin.dll'
    a1_script = A1/'verify_w3_a1.py'
    a1_files = sorted(p.name for p in A1.iterdir() if p.is_file()) if A1.exists() else []
    if not (ROOT/'captures/wave4_fm27').exists():
        blockers.append('captures/wave4_fm27 不存在；没有题述后续动态快照可用于 VAR/越位/点球/补时因果验证或 A6 长周期交叉核对。')
    if not (A1/'var_offside_penalty_stoppage_rvas.json').exists():
        blockers.append('A1 RVA/catalog JSON 不存在，现有 A1 文件仅 verify_w3_a1.py，无法将领域逻辑映射至可信候选函数。')
    # Re-run the supplied complete A6 verifier; its own 147 assertions and source
    # hashes are retained verbatim for traceability.
    proc = subprocess.run([sys.executable, str(A6/'verify_w3_a6.py')], cwd=str(ROOT), text=True, capture_output=True)
    a6_json_path = A6/'verification.json'
    a6_result = json.loads(a6_json_path.read_text(encoding='utf-8')) if a6_json_path.exists() else {}
    a6_pass = proc.returncode == 0 and a6_result.get('all_pass') is True
    a1_status = 'blocked_not_claimed_complete'
    result = {
      'schema': 1,
      'all_pass': bool(a6_pass and False),
      'scope': 'A6 full offline verifier rerun; A1 evidence availability audit only. No live match trace.',
      'a1': {'complete': False, 'status': a1_status, 'existing_files': a1_files,
             'partial_script_sha256': sha(a1_script) if a1_script.exists() else None,
             'blockers': blockers,
             'required_domains': ['VAR intervention/reversal probability and tolerance', 'offside geometry and interference', 'penalty decision and taker conversion', 'half-by-half added-time accumulation']},
      'a6': {'pass': a6_pass, 'returncode': proc.returncode,
             'checks_passed': sum(bool(v) for v in a6_result.get('checks', {}).values()),
             'checks_total': len(a6_result.get('checks', {})),
             'verification': a6_result,
             'source_verification_sha256': sha(a6_json_path) if a6_json_path.exists() else None},
      'wave4_fm27_present': CAP_W4.exists(),
      'dll_sha256': sha(dll) if dll.exists() else None,
      'notes': ['A6 verifier rerun is executable evidence, not a live function trace.',
                'all_pass=false is intentional: requested A1 reverse-engineering closure is unsupported by available evidence.']
    }
    (OUT/'verification.json').write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)+'\n', encoding='utf-8')
    print(f"A6={'PASS' if a6_pass else 'FAIL'} ({result['a6']['checks_passed']}/{result['a6']['checks_total']}); A1=BLOCKED; overall=FAIL-CLOSED")
    if proc.stdout:
        print(proc.stdout.strip())
    if proc.stderr:
        print(proc.stderr.strip(), file=sys.stderr)
    return 0 if a6_pass else 1

if __name__ == '__main__':
    raise SystemExit(main())
