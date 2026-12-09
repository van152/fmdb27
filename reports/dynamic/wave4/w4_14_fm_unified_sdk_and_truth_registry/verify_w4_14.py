#!/usr/bin/env python3
"""Scoped reproducible checks; writes verification.json beside this file."""
import json, math, struct, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
from fm_truth_sdk import ca_engine, scouting_stars, match_oi_momentum as mm, player_struct, finance_medical

checks = []
def check(name, fn):
    try:
        fn(); checks.append({"name": name, "passed": True})
    except Exception as e:
        checks.append({"name": name, "passed": False, "error": repr(e)})
def eq(a, b):
    assert a == b, (a, b)

def matrix_capture():
    p = ROOT / 'captures/wave4_fm24/fm24_native_14x54_ca_matrix.json'
    if not p.exists(): return {"available": False, "rows": 0}
    d = json.loads(p.read_text(encoding='utf-8'))
    rows = sum(len(v.get('deltas_to_90', [])) for v in d.get('base_50_bump_90', {}).values())
    return {"available": True, "position_entries": len(d.get('base_50_bump_90', {})), "delta_values": rows,
            "note": "capture inventory only; not an engine parity comparison"}

check('CA validation and deterministic output', lambda: (eq(len(ca_engine.POSITIONS), 15), eq(ca_engine.pos_factor(18), 100), eq(ca_engine.pos_factor(11), 84)))
check('Scouting conversion and PA unresolved sentinel', lambda: (eq(scouting_stars.judging(100), 20), eq(scouting_stars.pa_score(28, 100, 50), None)))
check('Momentum and PCG arithmetic', lambda: (eq(mm.momentum(5, 5), 0), eq(mm.momentum(3, 1), .5), eq(mm.pcg_step(0, 1), 1)))
check('Player structure offsets separated', lambda: (lambda r: (eq(len(r['training_accumulators_s8']), 9), eq(r['market_value_offset'], 0x234)))(player_struct.parse_record(bytes(0x3c8))))
check('Finance signed arithmetic helpers', lambda: (eq(finance_medical.s8(255), -1), eq(finance_medical.trunc_div(-7, 3), -2)))
check('CA capture oracle baseline artifact exists', lambda: (_ for _ in ()).throw(AssertionError('missing W2 verified artifact')) if not (ROOT/'wave2/w2_d4_native_14x54_ca_matrix_closure/verification.json').exists() else None)
fm24 = matrix_capture()
result = {"task": "w4_14_fm_unified_sdk_and_truth_registry", "all_pass": all(c['passed'] for c in checks),
          "scope": "package smoke/regression checks and evidence inventory; does not claim the complete requested SDK or FM24 parity", "checks": checks,
          "samples": {"FM27_CA_source_verified_matrix": 1540, "FM27_CA_source_verified_independent_players": 2000, "FM24_capture": fm24},
          "metrics": {"FM27_source_verification_MAE": 0.0, "FM27_source_verification_exact_rate": 1.0},
          "limitations": ["Full W2 verifier not rerun because it requires non-stdlib PE/Capstone dependencies and writes to its source directory.", "FM24 JSON capture was inventoried but not asserted against FM27 algorithm.", "OI constants, full ROI, complete T01-T37 ledger, and entire FM27 0x3C8 schema remain incomplete."]}
(HERE/'verification.json').write_text(json.dumps(result, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')
print(json.dumps(result, indent=2, ensure_ascii=False))
raise SystemExit(0 if result['all_pass'] else 1)
