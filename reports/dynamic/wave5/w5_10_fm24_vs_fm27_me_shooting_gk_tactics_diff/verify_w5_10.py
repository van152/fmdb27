"""Verify W5-10 against the allowlisted PE ranges and write the result."""
from collections import Counter
from hashlib import sha256
from itertools import product
import math
import struct

from fm24_vs_fm27_me_deep_diff import HERE, OUT, Image, record, save_json


def f32(value):
    return struct.unpack('<f', struct.pack('<f', value))[0]


def density(pressure, temperature):
    kelvin = f32(min(43, max(-30, temperature)) + f32(273.15))
    return max(f32(0.95), f32(f32(f32(pressure) * f32(0.0289644)) / f32(kelvin * f32(8.31446))))


def threshold(value, previous):
    value = f32(value)
    linear = f32(value * f32(1 / 24))
    quadratic = f32(f32(value * f32(-1 / 48)) * value)
    bound = f32(f32(quadratic + linear) + 2)
    half = f32(bound * 0.5)
    return max(f32(previous), f32(f32(bound - half) + half))


def distance(x, y, u, v):
    dx, dy = f32(f32(x) - f32(u)), f32(f32(y) - f32(v))
    return f32(math.sqrt(f32(f32(dx * dx) + f32(dy * dy))))


def goalkeeper_gate(word, reputation, signed):
    word &= 0xffff
    reputation = (reputation + 0x8000) % 0x10000 - 0x8000
    if signed and word >= 0x8000:
        word -= 0x10000
    return 0x1000000000 if word >= 118 and reputation > 7249 else 0


def error_stats(errors):
    values = sorted(errors)
    count = len(values)
    return dict(n=count, zero=values.count(0), mean=math.fsum(values) / count,
                p50=values[(count-1)//2], p95=values[math.ceil(count*0.95)-1], max=values[-1])


def arithmetic():
    pressures = range(70000, 110001, 5000)
    air = error_stats(abs(density(p, t) - max(0.95, p*0.0289644 / (8.31446*(min(43, max(-30, t))+273.15))))
                      for p, t in product(pressures, range(-60, 81)))
    quadratic = error_stats(abs(threshold(v, low) - max(low, 2+v/24-v*v/48))
                            for v, low in product((i/8 for i in range(641)), (-5, 0, 2, 3)))
    planar = error_stats(abs(distance(x, y, u, v) - math.hypot(x-u, y-v))
                         for x, y, u, v in product((-52.5, -16.459, 0, 16.459, 52.5), repeat=4))
    differences = {str(rep): sum(goalkeeper_gate(w, rep, False) != goalkeeper_gate(w, rep, True)
                                 for w in range(65536)) for rep in (7249, 7250)}
    return dict(air_density=air, quadratic=quadratic, planar_distance=planar,
                goalkeeper_words=131072, goalkeeper_disagreements=differences,
                paired_native_actions=0, native_error_distribution=None)


CONSTANTS = (273.15, 8.31446, 0.0289644, 0.95, 1/24, -1/48, 16.459, -16.459, 20.13, 2.44, -2.44, 7.32, 3.66)
WINDOWS = {
    'trajectory': ((0x43ED175, 0x43ED18F), (0x3E7A6, 0x3E7D6)),
    'goalkeeper_gate': ((0x2728F3E, 0x2728F63), (0x1DAB001, 0x1DAB022)),
    'oi_marking': ((0x44B1B52, 0x44B1B77), (0x488BC02, 0x488BC1F)),
    'oi_foot': ((0x5349B29, 0x5349B58), (0x4972876, 0x4972899)),
}
SITES = {
    24: (0x741723, 0x741753, 0x1A9CA18, 0x1A9CA20, 0x43ED8C8, 0x1C17767, 0x1C17BEE,
         0x2431573, 0x2431582, 0x242FB9F, 0x242FBAE),
    27: (0x47D3720, 0x47D3727, 0x47D372A, 0x47D3732, 0x47D376A, 0x47D3772,
         0x47D377A, 0x47D3782, 0x47D3786, 0x47D3793, 0x47D40A3, 0x47473C4,
         0x47473CF, 0x47473D7, 0x47473DB, 0x47473DF, 0x47473EA, 0x4747403,
         0x48C0FC6, 0x48C1005, 0x477A8BE, 0x477A8D1, 0x477A9CB, 0x348B31, 0x42FDCFA,
         0x7DA3EB, 0x7DA1A5, 0x12FB760, 0x452C523, 0x452C5EF, 0x47DB225, 0x47DB28C,
         0x47D8A89, 0x47DAA80, 0x483E5F3, 0x483E5FD, 0x5994E, 0x1A3A32, 0x1A3A41,
         0x381B409, 0x4C03DFB, 0x4C03E0F, 0x2AF1ED1, 0x42F638B, 0x270BAA9, 0x42F8B49, 0x42F50A9),
}


def window(image, lo, hi):
    owner = image.owner(lo)
    if owner is None or hi > image.functions[owner]:
        return []
    rows = [record(image, i) for i in image.instructions(owner, hi) if i.address >= lo]
    return rows if rows and rows[0]['rva'] == hex(lo) else []


def metric(a, b):
    a, b = Counter(a), Counter(b)
    n1, n2, same = a.total(), b.total(), (a & b).total()
    return dict(n24=n1, n27=n2, common=same, difference=1-2*same/(n1+n2) if n1+n2 else None)


def compare(a, b):
    def branches(rows):
        return [r['mnemonic'] for r in rows if r['mnemonic'].startswith(('j', 'cmov', 'set'))]

    def constants(rows):
        return [(r['mnemonic'], r['rip_first_4_bytes']) for r in rows
                if r['mnemonic'] in ('movss', 'mulss', 'addss', 'subss', 'divss', 'ucomiss', 'comiss')
                and 'rip_first_4_bytes' in r]

    return dict(instructions=metric((r['mnemonic'] for r in a), (r['mnemonic'] for r in b)),
                branches=metric(branches(a), branches(b)), constants=metric(constants(a), constants(b)))


def main():
    OUT.mkdir(exist_ok=True)
    images = {v: Image(v) for v in (24, 27)}
    constants = {v: {str(value): {kind: [hex(rva) for rva in image.find(struct.pack('<'+kind, value))]
                                 for kind in ('f', 'd')} for value in CONSTANTS} for v, image in images.items()}
    anchors = {}
    for v, image in images.items():
        owners = {image.owner(a) for a in SITES[v]} - {None}
        wanted = set(SITES[v])
        anchors[v] = {hex(i.address): record(image, i) for owner in sorted(owners)
                      for i in image.instructions(owner) if i.address in wanted}
    pairs = {}
    for name, (a, b) in WINDOWS.items():
        left, right = window(images[24], *a), window(images[27], *b)
        pairs[name] = dict(fm24=left, fm27=right, metrics=compare(left, right))
    samples = arithmetic()
    samples['aligned_sites'] = sum(map(len, anchors.values()))
    expected = {
        24: {0x2728F42:'721f', 0x43ED187:'f30f118ef00d0000', 0x2431582:'41b86c725256', 0x242FBAE:'41b874696555'},
        27: {0x1DAB006:'7c1a', 0x47D8A89:'f3410f114348', 0x452C5EF:'808ec10a000001',
             0x270BAA9:'0f118150280000', 0x1A3A32:'8996d02e0100'},
    }
    targets = {24: {0x741723:0x5A1D408, 0x741753:0x5A1D410, 0x1A9CA18:0x5A1D424, 0x1A9CA20:0x5A19008},
               27: {0x47D376A:0x4F937D0, 0x47D3772:0x4F937D4, 0x47D377A:0x4F937D8,
                    0x47D3786:0x4C5ED64, 0x47473C4:0x4F9FC84, 0x47473CF:0x4F9FC88, 0x483E5FD:0x4DDA260}}
    report = HERE / 'REPORT.md'
    evidence = OUT / 'evidence.json'
    save_json(evidence, dict(constants=constants, anchors=anchors, paired_windows=pairs))
    missing = {v: sorted(set(map(hex, SITES[v])) - anchors[v].keys()) for v in images}
    checks = dict(
        bounded_pe_identity=all(i.metadata['code_sha256'] == i.metadata['code_sha256_expected'] for i in images.values()),
        selected_instruction_bytes=all(images[v].read(r, len(bytes.fromhex(b))) == bytes.fromhex(b)
                                       for v, sites in expected.items() for r, b in sites.items()),
        aligned_anchors=not any(missing.values()),
        rip_targets=all(anchors[v].get(hex(r), {}).get('rip_target') == hex(t)
                        for v, sites in targets.items() for r, t in sites.items()),
        fm24_exact_coefficients_absent=all(not constants[24][str(x)][kind]
                                           for x in (8.31446, .0289644, 1/24, -1/48) for kind in ('f','d')),
        pitch_values=all(images[v].read(r, 4) == struct.pack('<f', value) for v, r, value in (
            (24,0x5A1D408,7.32), (24,0x5A1D410,2.44), (24,0x5A1D424,16.459), (24,0x5A19008,20.13),
            (27,0x507A3E8,7.32), (27,0x4DDA258,-2.44), (27,0x4DDA23C,16.459), (27,0x4DDA260,20.13))),
        paired_windows=all(p['fm24'] and p['fm27'] for p in pairs.values()),
        numeric_replay=all(samples[name]['max'] < limit for name, limit in
                           [('air_density',5e-7), ('quadratic',5e-5), ('planar_distance',2e-5)]),
        signed_gate=samples['goalkeeper_disagreements'] == {'7249': 0, '7250': 32768},
        report_nonempty=report.is_file() and report.stat().st_size > 0,
    )
    ok = all(checks.values())
    result = dict(all_pass=ok, artifact_verification_pass=ok, exact_engine_closed=False,
                  samples=samples, checks=checks, missing_anchors=missing,
                  scope=dict(addresses='PE RVA', native_error_distribution=None,
                             open=['FM24 air density and fixed cadence','native shot accuracy and xG',
                                   'save outcome','paired rules decisions','paired team tactics effects']),
                  binary={v: i.metadata for v, i in images.items()},
                  report_sha256=sha256(report.read_bytes()).hexdigest() if report.is_file() else None,
                  evidence_sha256=sha256(evidence.read_bytes()).hexdigest())
    save_json(HERE / 'verification.json', result)
    print(f'{sum(checks.values())}/{len(checks)} checks passed. Missing anchors: {missing}')
    print('Failed:', [name for name, passed in checks.items() if not passed])
    return int(not ok)


if __name__ == '__main__':
    raise SystemExit(main())
