"""Verify the W5-19 machine-code evidence and bounded reimplementation."""
from hashlib import file_digest
import json
from pathlib import Path
from random import Random
import re
import sys

from inspect_w5_19 import BINARY, ROOT, Image
from reimpl_rating_consistency import (
    ATTRIBUTES_COUNT, ATTRIBUTES_OFFSET, CONSISTENCY_INDEX, IMPORTANT_MATCHES_INDEX,
    RatingFields, hidden_attributes, legacy_consistency_bonus, pcg_xsh_rr32,
    qme_accumulate_fixed_fields, qme_first_maximum, qme_normalize,
    qme_rating_random_branch, qme_short_appearance_base,
)

OUT = Path(__file__).resolve().parent
L3 = '[L3-静态反汇编确认]'
PENDING = '[待进一步动态验证]'

# (instruction RVA, bytes) from linear decoding of the owning .pdata functions.
ANCHORS = {
    'attribute_parser': {
        0x35E1CFD: '488d15f906aa01', 0x35E1D20: '40b53b',
        0x35E1E15: '488d15f705aa01', 0x35E1E27: '40b53e',
        0x35E1E5A: '488d15c405aa01', 0x35E2B87: '885c0808',
    },
    'attribute_readers': {
        0x2550E0F: '0fb6838b010000', 0x2550E22: '83c64b',
        0x2550E48: '8d4e32', 0x2550E4B: '3c10',
        0x344E850: '0fb6818b010000', 0x344E997: '0fb6878e010000',
        0x295B6C7: '488d15efc26302',
    },
    'rating_table_and_callers': {
        0x3ADF11B: '488d15fe1b6001', 0x3ADF186: '488d0dc21b6001',
        0x3ADF20B: '488d0d761b6001', 0x455F4AE: 'e87dfd57ff',
        0x455F394: 'e8b7000000', 0x39FB3F4: 'e8a79eb500',
        0x39FB3FF: 'e89c9eb500', 0x4556AEF: 'e8ace7ffff',
        0x4555339: 'e892660000', 0x4C2C00B: '488906',
    },
    'qme_baseline': {
        0x455BA54: '41837818ff', 0x455BAF8: '3c1d',
        0x455BAFC: 'c7864c01000000190000', 0x455BB22: 'c7864c0100002a170000',
        0x455BB41: 'c7864c01000047180000', 0x455BB62: 'c7864c0100005a190000',
        0x455BB6E: 'c7864c010000f2170000', 0x455BB80: 'c7864c01000092180000',
        0x455BB8C: 'c7864c0100009c180000', 0x455BBA0: 'c7864c01000028190000',
        0x455F079: 'c7864c010000f6180000', 0x455F088: 'c7864c01000079180000',
        0x455F09E: 'c7864c010000de170000', 0x455F0B4: 'c7864c01000088180000',
        0x455F0C3: 'c7864c01000042180000', 0x455F0DD: 'c7864c0100007e180000',
    },
    'qme_fixed_and_writeback': {
        0x455D7A1: '69c0a8fdffff', 0x455D7C8: '4569da5e010000',
        0x455D7D9: '4469d338ffffff', 0x455D7ED: '69c012fdffff',
        0x455D7FE: '428d5c10c4', 0x455D80E: '4469d87cfcffff',
        0x455D819: '458d941bf4010000', 0x455D824: '4d69f2d34d6210',
        0x455D854: '458d5c1b05', 0x455D85C: '4d69db67666666',
        0x455D879: '4181fbe8030000', 0x455D8AF: '89864c010000',
        0x455D8B5: '458890b7000000', 0x455D8BC: '6641899886000000',
    },
    'qme_candidate_comparison': {
        0x4555341: 'b22a', 0x455534E: '7e14', 0x4555360: '4c896e10',
        0x4555367: 'b232', 0x4555374: '7e9a', 0x4555386: '4c896e18',
        0x45553E7: '83f80f', 0x4555495: '0081c0000000',
    },
    'qme_random': {
        0x455EBBA: '0fbe8efe000000', 0x455EBF6: '440fbe96fb000000',
        0x455EC2F: '448b8e44010000', 0x455EC88: '49bf2d7f954c2df45158',
        0x455ECA4: 'bb19000000', 0x455ECDF: '0f8dc7000000',
        0x455ED15: '4969cbee020000', 0x455ED22: '8d8aa2feffff',
        0x455ED28: '898e4c010000',
    },
}

SCOPE = {
    'match_rating': {
        'status': 'partial', 'confirmed': 'QME baseline writes, one fixed counter branch, normalization, and data schema',
        'open': 'Full match engine live/post-match accumulator, on-pitch event IDs and coefficient rows, eligibility and Player of the Match',
    },
    'consistency': {
        'status': 'partial', 'confirmed': 'Attribute namespace, storage index, and local non-attributed consumer arithmetic',
        'open': 'In-match source-to-destination trace, RNG distribution and affected attributes',
    },
    'important_matches': {
        'status': 'partial', 'confirmed': 'Attribute namespace, storage index, reader, and a separate scale_by_important_matches registration',
        'open': 'Match use, tournament/derby/knockout gates and adjusted attributes',
    },
}


def record(checks, name, passed, **details):
    checks[name] = {'pass': bool(passed), **details}


def evidence(image, checks):
    decoded = {}
    for name, anchors in ANCHORS.items():
        rows = []
        for address, expected in anchors.items():
            owner = image.owner(address)
            if owner is not None and owner not in decoded:
                start, end = owner
                decoded[owner] = {ins.address: ins for ins in image.disassemble(start, end - start)}
            instruction = decoded.get(owner, {}).get(address)
            observed = instruction.bytes.hex() if instruction else None
            rows.append({
                'rva': f'0x{address:08X}', 'expected': expected, 'observed': observed,
                'instruction': f'{instruction.mnemonic} {instruction.op_str}' if instruction else None,
                'pass': observed == expected,
            })
        record(checks, name, all(row['pass'] for row in rows), level=L3, instructions=rows)
    literals = {
        0x50823FD: b'Consistency\0', 0x5082413: b'Important Matches\0',
        0x5082425: b'Important_Matches\0', 0x50E0D20: b'player_ratings_data\0',
        0x50E0D4F: b'start_value\0', 0x50E0D88: b'expected_score_data\0',
        0x4F979BD: b'scale_by_important_matches\0',
        0x50AAF7D: b'simatchshared::TSF_MATCH_RATING_TIME_ON\0',
    }
    record(checks, 'binary_literals', all(image.raw(rva, len(data)) == data for rva, data in literals.items()),
           level=L3, strings={f'0x{rva:X}': data[:-1].decode('ascii') for rva, data in literals.items()})


def signed32(value):
    return (value + 2**31) % 2**32 - 2**31


def native_rounding(value, addend, multiplier, shift, ceiling):
    product = signed32(value + addend) * multiplier
    quotient = (product >> shift) + int(product < 0)
    return min(ceiling, quotient if quotient >= 2 else 1)


def reference_fields(value):
    value = signed32(value)
    return RatingFields(value, native_rounding(value, 500, 0x10624DD3, 38, 10),
                        native_rounding(value, 5, 0x66666667, 34, 1000))


def reference_draw(state, increment):
    state %= 2**64
    mixed = ((state ^ (state >> 18)) >> 27) % 2**32
    rotation = state // 2**59
    low, high = mixed % 2**rotation, mixed // 2**rotation
    return high + low * 2**(32 - rotation), (state * 6364136223846793005 + increment) % 2**64


def replay(checks):
    rng = Random(519)
    scores = [-2**31, -500, 0, 9, 14, 15, 1499, 1500, 6399, 6400, 9499, 9500, 9994, 9995, 10000, 2**31 - 1]
    scores += [rng.randrange(-20_000, 30_000) for _ in range(4096)]
    scores += [rng.randrange(-2**31, 2**31) for _ in range(4096)]
    record(checks, 'qme_normalization_replay', all(qme_normalize(x) == reference_fields(x) for x in scores),
           method='independent signed multiply/shift transcription', samples=len(scores))

    counters = [[0] * 6, [255] * 6, [0, 0, 0, 1, 0, 0], [0, 0, 0, 2, 0, 0]]
    counters.extend([rng.choices(range(256), k=6) for _ in range(4096)])
    def fixed_reference(stats):
        x91, x92, x93, xaa, xab, xd4 = stats
        subtotal = 6400 + 550 * x92 - 200 * x91 - 750 * x93 - 600 * xd4
        adjusted = subtotal - 60 * (xaa == 1)
        return reference_fields(adjusted - 900 * xab)

    record(checks, 'qme_fixed_counter_replay', all(
        qme_accumulate_fixed_fields(6400, *stats) == fixed_reference(stats) for stats in counters),
        samples=len(counters), method='independent register-flow transcription; synthetic native counters')

    states = [(rng.getrandbits(64), rng.getrandbits(64) | 1) for _ in range(2048)]
    random_outcomes = [False, False]
    random_ok = True
    for index, (state, increment) in enumerate(states):
        weight = index % 26
        a, state1 = reference_draw(state, increment)
        b, state2 = reference_draw(state1, increment)
        random_ok &= pcg_xsh_rr32(state, increment) == (a, state1)
        hit = a * weight // 2**32 < b * (25 - weight) // 2**32
        random_outcomes[hit] = True
        expected = (7200, state2)
        if hit:
            c, state3 = reference_draw(state2, increment)
            expected = (6850 - c * 750 // 2**32, state3)
        random_ok &= qme_rating_random_branch(7200, weight, state, increment) == expected
    record(checks, 'qme_rng_replay', random_ok and all(random_outcomes), samples=len(states),
           method='synthetic PCG states, both taken and skipped branches')

    baselines = [(2, 29, 6400), (2, 30, None), (-1, 90, 6400), (2, 90, None), (2, 255, 6400)]
    record(checks, 'qme_baseline_examples', all(qme_short_appearance_base(a, b) == c for a, b, c in baselines),
           samples=len(baselines))
    candidates = [([], None), ([0, -10], None), ([6, 8, 8, 6], 1), ([12, 14, 16], 2)]
    record(checks, 'qme_candidate_tie_examples', all(qme_first_maximum(a) == b for a, b in candidates),
           samples=len(candidates))
    bonuses = [(raw, scaled) for raw in range(101) for scaled in (False, True)]
    record(checks, 'legacy_consistency_bonus_replay', all(
        legacy_consistency_bonus(raw, scaled) == (75 if raw >= 98 and scaled or raw == 20 and not scaled
                                                else 50 if raw >= (78 if scaled else 16) else 0)
        for raw, scaled in bonuses), samples=len(bonuses))
    record(checks, 'attribute_indices', (
        ATTRIBUTES_OFFSET == 0x150 + 15 and ATTRIBUTES_COUNT == 54
        and ATTRIBUTES_OFFSET + CONSISTENCY_INDEX == 0x18B
        and ATTRIBUTES_OFFSET + IMPORTANT_MATCHES_INDEX == 0x18E
        and hidden_attributes(bytes(range(54))) == (0x3B - 15, 0x3E - 15)), samples=1)
    return {
        'normalization': len(scores), 'fixed_counters': len(counters), 'rng_states': len(states),
        'short_appearance_cases': len(baselines), 'candidate_cases': len(candidates),
        'consistency_reader_cases': len(bonuses), 'attribute_block_cases': 1,
        'native_match_oracles': 0,
    }


def main():
    checks = {}
    truth = (ROOT / 'docs' / 'TRUTH_TABLE.md').read_text(encoding='utf-8')
    baseline_row = next(line for line in truth.splitlines() if '| FM27 `game_plugin.dll` |' in line)
    expected_sha = re.search(r'\b[0-9a-f]{64}\b', baseline_row).group()
    image = Image()
    with BINARY.open('rb') as binary_file:
        sha256 = file_digest(binary_file, 'sha256').hexdigest()
    binary = {
        'path': BINARY.relative_to(ROOT).as_posix(), 'sha256': sha256,
        'size_bytes': BINARY.stat().st_size, 'image_base': hex(image.pe.OPTIONAL_HEADER.ImageBase),
        'image_size': hex(image.pe.OPTIONAL_HEADER.SizeOfImage),
        'timestamp': hex(image.pe.FILE_HEADER.TimeDateStamp), 'truth_table_expected_sha256': expected_sha,
    }
    record(checks, 'binary_identity', sha256 == expected_sha and binary['size_bytes'] == 406938072
           and binary['image_base'] == '0x180000000' and binary['image_size'] == '0x1849a000'
           and binary['timestamp'] == '0x6aff57a2')
    evidence(image, checks)
    samples = replay(checks)
    report = OUT / 'REPORT.md'
    record(checks, 'report_on_disk', report.is_file() and report.stat().st_size > 0,
           size_bytes=report.stat().st_size if report.is_file() else 0)
    artifact_pass = all(check['pass'] for check in checks.values())
    exact_engine_closed = all(item['status'] == 'closed' for item in SCOPE.values())
    result = {'all_pass': artifact_pass and exact_engine_closed, 'artifact_verification_pass': artifact_pass,
              'exact_engine_closed': exact_engine_closed, 'samples': samples, 'checks': checks,
              'scope': SCOPE, 'binary': binary, 'python': sys.version.split()[0]}
    destination = OUT / 'verification.json'
    temporary = destination.with_suffix('.json.tmp')
    temporary.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    temporary.replace(destination)
    print(json.dumps({key: result[key] for key in ('all_pass', 'artifact_verification_pass', 'exact_engine_closed', 'samples')}))
    if not artifact_pass:
        print('Failed checks:', ', '.join(name for name, check in checks.items() if not check['pass']))
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
