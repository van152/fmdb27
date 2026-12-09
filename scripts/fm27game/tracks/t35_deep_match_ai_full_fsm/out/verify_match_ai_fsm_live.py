#!/usr/bin/env python3
"""Evidence-bounded verifier. Optional live reads use only the project's read-only broker."""
from __future__ import annotations
import argparse
import json
import math
import random
import struct
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(HERE))
from reimpl_match_ai_fsm import (  # noqa: E402
    DecisionDomain, UnresolvedDecision, confirmed_2d_distance_delta,
    confirmed_distance_accumulate, decide, f32, observed_normalize_displacement_3d,
)

OUT = HERE / "verify_result.json"

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--pid', type=int, default=None, help='optional fm.exe PID; uses t25_live_broker read-rva only')
    args = ap.parse_args()
    checks = []
    def add(name, passed, detail):
        checks.append({'name': name, 'pass': bool(passed), 'detail': detail})

    try:
        sys.path.insert(0, str(ROOT / 'scripts'))
        from t25_re_toolkit import PluginToolkit
        pe = PluginToolkit()
        try:
            signatures = {
                0x1BC240: '5657534883ec2089d74889ce488d05e5',
                0x4C2A2F0: '56574883ec2889d74889cee8d0b3feff',
                0x4C2DA40: '56574883ec2889d74889cee8107dfeff',
                0x4C2FD10: '4889d0c702800000',
                0x42D64E0: '31c0c3cccccccccc',
                0x35D780: '5657534883ec404c89c64889d34889cf',
                0x4993230: '41574156565755534883ec58450fb650',
                0x492D060: '415741564154565755534881ec900000',
                0x492D131: '488b8424f00000000f284c24600f28100f5cca0f28f10f59f1f30f16def30f58de0f2e1deb1b33000f863a0600000f12f6f30f58f30f',
                0x4C5ED44: 'cdcccc3d',
            }
            mismatches = []
            for rva, expected in signatures.items():
                if pe.read_rva(rva, len(bytes.fromhex(expected))) != bytes.fromhex(expected):
                    mismatches.append(hex(rva))
            pdata_ok = pe.find_func(0x35D890) == pe.find_func(0x35E646) and pe.find_func(0x35D890)[0] == 0x35D890
            constant_ok = struct.unpack('<f', pe.read_rva(0x4C5ED44, 4))[0] == f32(0.1)
            add('static_targeted_code_bytes', not mismatches, f"10 RVA anchors; mismatches={mismatches}")
            add('pdata_function_boundary', pdata_ok, '0x35D890 is entry; 0x35E646 is interior')
            add('rdata_f32_0_1', constant_ok, 'RVA 0x4C5ED44')
        finally:
            pe.close()
    except Exception as exc:
        add('static_dll_checks', False, f'{type(exc).__name__}: {exc}')

    try:
        assert confirmed_2d_distance_delta((0, 0), (3, 4)) == 5.0
        assert confirmed_distance_accumulate(2, (0, 0), (3, 4)) == 7.0
        rng = random.Random(3501)
        for _ in range(5000):
            p = (rng.uniform(-1e4, 1e4), rng.uniform(-1e4, 1e4))
            q = (rng.uniform(-1e4, 1e4), rng.uniform(-1e4, 1e4))
            dx, dy = f32(f32(p[0])-f32(q[0])), f32(f32(p[1])-f32(q[1]))
            ref = f32(math.sqrt(f32(f32(dx*dx)+f32(dy*dy))))
            assert struct.pack('<f', ref) == struct.pack('<f', confirmed_2d_distance_delta(p, q))
        add('distance_helper_5000_software_vectors', True, 'software formula self-test; not native game backtest')
    except Exception as exc:
        add('distance_helper_5000_software_vectors', False, f'{type(exc).__name__}: {exc}')

    try:
        assert observed_normalize_displacement_3d((0,0,0), (1,2,2)) == tuple(f32(x) for x in (1/3,2/3,2/3))
        rng = random.Random(0x492D060)
        for _ in range(5000):
            p = tuple(rng.uniform(-100,100) for _ in range(3))
            q = tuple(rng.uniform(-100,100) for _ in range(3))
            d = tuple(f32(f32(q[i])-f32(p[i])) for i in range(3))
            sq = f32(f32(f32(d[0]*d[0])+f32(d[1]*d[1]))+f32(d[2]*d[2]))
            out = observed_normalize_displacement_3d(p,q,(9,9,9))
            if sq > f32(0.1):
                length = f32(math.sqrt(sq))
                assert out == tuple(f32(v/length) for v in d)
            else:
                assert out == (9.0,9.0,9.0)
        add('spatial_helper_5000_software_vectors', True, 'software formula self-test; not a native decision comparison')
    except Exception as exc:
        add('spatial_helper_5000_software_vectors', False, f'{type(exc).__name__}: {exc}')

    try:
        for domain in DecisionDomain:
            try:
                decide(domain, {})
                raise AssertionError(f'{domain.value} returned a fabricated action')
            except UnresolvedDecision:
                pass
        cat = json.loads((HERE / 'match_ai_fsm_catalog.json').read_text(encoding='utf-8'))
        assert cat['status'] == 'partial_evidence_only_full_fsm_not_recovered'
        assert all(v['status'] == 'unresolved' for v in cat['requested_fsm_domains'].values())
        add('fail_closed_and_catalog_scope', True, 'all four unrecovered domains reject invented decisions')
    except Exception as exc:
        add('fail_closed_and_catalog_scope', False, f'{type(exc).__name__}: {exc}')

    live = {'status': 'skipped', 'reason': 'no --pid supplied; no live process read performed'}
    if args.pid is not None:
        try:
            broker = ROOT / 'scripts' / 't25_live_broker.py'
            res = subprocess.run([sys.executable, str(broker), '--pid', str(args.pid), 'read-rva', '0x1B6640', '7'],
                                 text=True, capture_output=True, timeout=45)
            if res.returncode:
                raise RuntimeError(res.stderr.strip() or res.stdout.strip())
            payload = json.loads(res.stdout)
            got = bytes.fromhex(payload['hex'])
            expected = bytes.fromhex('488b8180020000')
            ok = got == expected
            live = {'status': 'passed' if ok else 'failed', 'pid': args.pid, 'module_base': payload.get('module_base'), 'bytes': got.hex()}
            add('optional_live_readonly_entry_signature', ok, json.dumps(live))
        except Exception as exc:
            live = {'status': 'failed', 'pid': args.pid, 'error': f'{type(exc).__name__}: {exc}'}
            add('optional_live_readonly_entry_signature', False, live['error'])

    required = [c for c in checks if not c['name'].startswith('optional_live_')]
    all_pass = all(c['pass'] for c in required) and all(c['pass'] for c in checks if c['name'].startswith('optional_live_'))
    result = {
        'all_pass': all_pass,
        'checks': checks,
        'summary': {
            'checks_passed': sum(c['pass'] for c in checks),
            'checks_total': len(checks),
            'native_fsm_recovered': False,
            'native_game_backtest_samples': 0,
            'synthetic_vectors': 10000,
            'live_read': live,
            'meaning': 'all_pass applies to bounded static/helper checks only; it does not assert that the native AI FSM is recovered.'
        }
    }
    OUT.write_text(json.dumps(result, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if all_pass else 1

if __name__ == '__main__':
    raise SystemExit(main())
