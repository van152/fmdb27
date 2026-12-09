#!/usr/bin/env python3
"""Fail-closed A1 evidence inventory; deliberately does not invent match logic."""
import json
from pathlib import Path

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
A1 = ROOT/'wave3/w3_a1_var_offside_penalty_stoppage'
required = {
    'rva_catalog': A1/'var_offside_penalty_stoppage_rvas.json',
    'wave4_event_captures': ROOT/'captures/wave4_fm27',
}
checks = {name: path.exists() for name, path in required.items()}
files = sorted(p.name for p in A1.iterdir() if p.is_file()) if A1.exists() else []
result = {
    'all_pass': False,
    'status': 'blocked_not_claimed_complete',
    'checks': checks,
    'existing_a1_files': files,
    'missing_evidence': [name for name, ok in checks.items() if not ok],
    'required_analysis': ['VAR intervention/reversal probability and tolerance',
                          'offside geometry and interference',
                          'penalty decision and taker conversion',
                          'first/second-half added-time accumulation'],
    'note': 'This inventory is not a substitute for the requested reverse-engineering closure. No unsupported RVA, formula, or result is emitted.'
}
(OUT/'a1_evidence_status.json').write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
print('A1 BLOCKED; evidence inventory written; no logic claims made')
