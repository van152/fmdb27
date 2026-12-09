#!/usr/bin/env python3
"""Reproducibility checks for evidence-bounded T35 match-AI work."""
from __future__ import annotations
import json
import math
import random
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "out"))
from reimpl_match_ai_fsm import (  # noqa: E402
    DecisionDomain, UnresolvedDecision, confirmed_2d_distance_delta,
    confirmed_distance_accumulate, decide, f32, observed_normalize_displacement_3d,
)

OUT = Path(__file__).resolve().parent / "verify_match_ai_fsm_result.json"
checks = []

def check(name, fn):
    try:
        extra = fn()
        checks.append({"name": name, "pass": True, "detail": extra or "ok"})
    except Exception as exc:
        checks.append({"name": name, "pass": False, "detail": f"{type(exc).__name__}: {exc}"})

def distance_selftest():
    assert confirmed_2d_distance_delta((0, 0), (3, 4)) == 5.0
    assert confirmed_distance_accumulate(2.0, (0, 0), (3, 4)) == 7.0
    rng = random.Random(3501)
    for _ in range(5000):
        p = (rng.uniform(-1e4, 1e4), rng.uniform(-1e4, 1e4))
        q = (rng.uniform(-1e4, 1e4), rng.uniform(-1e4, 1e4))
        got = confirmed_2d_distance_delta(p, q)
        dx = f32(f32(p[0]) - f32(q[0]))
        dy = f32(f32(p[1]) - f32(q[1]))
        expected = f32(math.sqrt(f32(f32(dx * dx) + f32(dy * dy))))
        assert struct.pack('<f', got) == struct.pack('<f', expected)
    return "5000 deterministic synthetic vectors; exact agreement with the encoded f32 formula (not native-game validation)"

def spatial_helper_selftest():
    assert observed_normalize_displacement_3d((0, 0, 0), (0.1, 0, 0), (7, 8, 9)) == (7.0, 8.0, 9.0)
    got = observed_normalize_displacement_3d((0, 0, 0), (1, 2, 2))
    assert all(abs(got[i] - e) < 1e-6 for i, e in enumerate((1/3, 2/3, 2/3)))
    rng = random.Random(0x492D060)
    for _ in range(5000):
        p = tuple(rng.uniform(-100, 100) for _ in range(3))
        q = tuple(rng.uniform(-100, 100) for _ in range(3))
        got = observed_normalize_displacement_3d(p, q, (9, 9, 9))
        d = tuple(f32(f32(q[i]) - f32(p[i])) for i in range(3))
        s = f32(f32(f32(d[0]*d[0]) + f32(d[1]*d[1])) + f32(d[2]*d[2]))
        if not s > f32(0.1):
            assert got == (9.0, 9.0, 9.0)
        else:
            length = f32(math.sqrt(s))
            assert all(got[i] == f32(d[i] / length) for i in range(3))
    return "5000 deterministic synthetic vectors for isolated squared-distance threshold/normalization block; not native decision validation"

def fail_closed():
    try:
        decide(DecisionDomain.POSSESSION, {})
    except UnresolvedDecision:
        return "unrecovered decisions fail closed instead of returning invented action"
    raise AssertionError("unresolved decision unexpectedly returned an action")

def targeted_disassembly_signatures():
    sys.path.insert(0, str(ROOT / "scripts"))
    from t25_re_toolkit import PluginToolkit
    toolkit = PluginToolkit()
    try:
        signatures = {
            0x1BC240: bytes.fromhex('5657534883ec2089d74889ce488d05e5'),
            0x4C2A2F0: bytes.fromhex('56574883ec2889d74889cee8d0b3feff'),
            0x4C2DA40: bytes.fromhex('56574883ec2889d74889cee8107dfeff'),
            0x4C2FD10: bytes.fromhex('4889d0c702800000'),
            0x42D64E0: bytes.fromhex('31c0c3cccccccccc'),
            0x35D780: bytes.fromhex('5657534883ec404c89c64889d34889cf'),
            0x4993230: bytes.fromhex('41574156565755534883ec58450fb650'),
            0x492D060: bytes.fromhex('415741564154565755534881ec900000'),
            0x492D131: bytes.fromhex('488b8424f00000000f284c24600f28100f5cca0f28f10f59f1f30f16def30f58de0f2e1deb1b33000f863a0600000f12f6f30f58f30f'),
            0x4C5ED44: bytes.fromhex('cdcccc3d'),
        }
        for rva, expected in signatures.items():
            assert toolkit.read_rva(rva, len(expected)) == expected, f"signature mismatch at {rva:#x}"
        assert toolkit.find_func(0x35D890) == toolkit.find_func(0x35E646)
        assert toolkit.find_func(0x35D890)[0] == 0x35D890
        assert struct.unpack('<f', toolkit.read_rva(0x4C5ED44, 4))[0] == f32(0.1)
        return "9 targeted code signatures, 0.1f constant, and .pdata boundary checked from DLL; 0x35E646 confirmed interior"
    finally:
        toolkit.close()

def artifact_schema():
    d = json.loads((Path(__file__).resolve().parent / 'match_ai_evidence.json').read_text())
    assert d['status'] == 'partial_evidence_only_not_full_fsm'
    assert len(d['requested_domains']) == 4
    assert all(x['status'] == 'unresolved' for x in d['requested_domains'].values())
    return "catalog explicitly labels all four requested domains unresolved"

check('f32_distance_helper_5000_synthetic_vectors', distance_selftest)
check('movement_spatial_helper_5000_synthetic_vectors', spatial_helper_selftest)
check('decision_stub_fails_closed', fail_closed)
check('targeted_disassembly_signatures_and_pdata', targeted_disassembly_signatures)
check('evidence_catalog_scope', artifact_schema)
all_pass = all(x['pass'] for x in checks)
result = {
    'all_pass': all_pass,
    'checks': checks,
    'summary': {
        'checks_passed': sum(x['pass'] for x in checks),
        'checks_total': len(checks),
        'native_fsm_recovered': False,
        'native_game_backtest_samples': 0,
        'note': 'PASS means reproducibility of the bounded helper and honesty/schema checks only; it does not mean the requested AI FSM is recovered.'
    }
}
OUT.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
print(json.dumps(result, indent=2))
raise SystemExit(0 if all_pass else 1)
