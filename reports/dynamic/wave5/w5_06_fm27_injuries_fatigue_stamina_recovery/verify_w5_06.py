"""Verify W5-06 against the FM27 disk image and archived live captures."""
from collections import Counter
from datetime import date, timedelta
import hashlib
import json
import struct
import sys

import numpy as np

from analyze_binary import DLL, HERE, IMAGE_BASE, Image
import reimpl_injury_fitness as model

CAPTURES = HERE.parents[1] / 'captures'
EXPECTED_SHA256 = '4781439443abfb4b8197de03f1bed5b76063c862d014cfe01c5f54d83c9875ee'
WAVES = {
    'wave2_dynamic': ('clean_snap_t0', 'clean_snap_t1', 'clean_snap_t30'),
    'wave4_fm27': ('snap_t0', 'snap_t_hook10', 'snap_t_d243'),
}
FIELDS = ('injury_proneness', 'natural_fitness', 'sharpness', 'jadedness', 'condition')
POOLS = ('PLAYER_AND_MATCH_INJURY', 'PLAYER_INJURY', 'INJURY_HISTORY')
SIGNATURES = {
    0x02F1F94A: 'e8f1750100', 0x02F1FAD6: 'e865740100',
    0x02F20E23: 'e8a86b0100', 0x02F21630: 'e8db650100',
    0x02F37019: '410fbe5630', 0x02F3703E: 'ba01000000',
    0x02F370B3: '4183f802440f4cc24183f846ba46000000410f4cd0',
    0x02F3712A: '41d3c8', 0x02F37148: '496bd04648c1ea1081e200007f0081c200001e00c1ea10',
    0x02F37180: '440fb6af8f010000', 0x02F3718A: '0fb68f91010000',
    0x02F3793C: 'f30f2cd1', 0x03868532: 'e819fc96fd', 0x0386854E: '0fbe403f',
    0x03868618: '490faff848c1ef20480fbed14839d70f9cc1',
    0x03868955: '81f90dfeffff', 0x03868973: '66898e5a020000',
    0x038689C9: '29d17e2283fb04', 0x038689E3: 'c1ea0201d06689865a020000',
    0x0386932A: 'f30f5e3d968b5e01', 0x03869F45: '4181fdad0d0000b8ac0d0000',
    0x0386A005: '66898e5c020000', 0x0386A02A: '6689be58020000',
    0x016DB78B: '410fbf875a020000', 0x016DB793: '3dfb000000',
}
CONSTANTS = {0x04C58A78: 100.0, 0x04C5ED60: 0.15, 0x04DFD068: 0.9,
             0x04C594D0: 0.75, 0x04C58A74: 1.0, 0x04E51EC8: 20000.0}


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def install_json(path, payload):
    temp = path.with_suffix('.json.tmp')
    temp.write_text(json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False) + '\n', encoding='utf-8')
    temp.replace(path)


def describe(values):
    values = np.asarray(values)
    if not values.size:
        return {'n': 0}
    quantiles = np.percentile(values, [0, 5, 25, 50, 75, 95, 100])
    return {
        'n': int(values.size),
        **dict(zip(('min', 'p05', 'p25', 'median', 'p75', 'p95', 'max'), map(float, quantiles), strict=True)),
        'mean': float(values.mean()), 'mae_from_zero': float(np.abs(values).mean()),
        'zero': int(np.count_nonzero(values == 0)), 'negative': int(np.count_nonzero(values < 0)),
        'positive': int(np.count_nonzero(values > 0)), 'modes': Counter(values.tolist()).most_common(8),
    }


def read_snapshot(directory):
    meta = read_json(directory / 'meta.json')
    rows = read_json(directory / 'players_sample.json')
    blob = (directory / 'players_sample.bin').read_bytes()
    virtual_table = int(meta['module_base'], 16) + 0x4E893D8
    excluded, mismatches = Counter(), Counter()
    columns = {field: [] for field in FIELDS}
    raw_ids, broker_ids = Counter(), Counter()
    players = {}
    for row in rows:
        if row.get('shift') != 0 or int(row['vt_rva'], 16) != 0x4E893D8:
            excluded['other_layout'] += 1
            continue
        start, size = row['bin_offset'], row['bin_size']
        if size < 0x3C8 or not 0 <= start <= len(blob) - size:
            mismatches['object_bounds'] += 1
            continue
        if int.from_bytes(blob[start:start + 8], 'little') != virtual_table:
            mismatches['vtable'] += 1
            continue
        decoded = model.decode_player(blob, start)
        attrs = np.frombuffer(blob, dtype='u1', count=3, offset=start + 0x18F)
        words = np.frombuffer(blob, dtype='<i2', count=3, offset=start + 0x258)
        reference = (int(attrs[0]), int(attrs[2]), int(words[0]), int(words[1]), int(words[2]) & 0xFFFF)
        for field, expected in zip(FIELDS, reference, strict=True):
            value = getattr(decoded, field)
            columns[field].append(value)
            if value != expected:
                mismatches[field] += 1
        uid = struct.unpack_from('<I', blob, start + 0x294)[0]
        birth_day, birth_year = struct.unpack_from('<HH', blob, start + 0x310)
        broker_ids[row['uid']] += 1
        raw_ids[uid] += 1
        players[uid] = (decoded, (birth_year, birth_day & 0x1FF))
    for uid, count in raw_ids.items():
        if count != 1 or uid in (0, 0xFFFFFFFF):
            excluded['ambiguous_raw_id'] += count
            del players[uid]
    pools = read_json(directory / 'pools_live.json')
    eligible = len(columns['condition'])
    return {
        'date': meta['current_date_str'], 'packed_date': meta['current_date_raw'], 'rows': len(rows),
        'eligible': eligible, 'unique_joinable_uids': len(players), 'excluded': dict(excluded),
        'broker_uid_distinct': len(broker_ids), 'raw_id_distinct': len(raw_ids),
        'decode_comparisons': eligible * len(FIELDS), 'decode_mismatches': dict(mismatches),
        'fields': {name: describe(values) for name, values in columns.items()},
        'pool_used': {name: pools.get(name, {}).get('used') for name in POOLS},
    }, players


def packed_date(word):
    return date(word >> 16, 1, 1) + timedelta(days=(word & 0x1FF) - 1)


def pair_snapshots(first, last):
    first_meta, first_players = first
    last_meta, last_players = last
    common = first_players.keys() & last_players.keys()
    matching = [uid for uid in sorted(common) if first_players[uid][1] == last_players[uid][1]]
    return {
        'days': (packed_date(last_meta['packed_date']) - packed_date(first_meta['packed_date'])).days,
        'matched_uids': len(matching), 'birth_date_mismatches': len(common) - len(matching),
        'first_only': len(first_players) - len(common), 'last_only': len(last_players) - len(common),
        'deltas': {name: describe([getattr(last_players[uid][0], name) - getattr(first_players[uid][0], name)
                                  for uid in matching]) for name in FIELDS},
    }


def audit_wave1():
    staff = read_json(CAPTURES / 'wave1' / 'staff_live_3000.json')
    pool_rows = read_json(CAPTURES / 'wave1' / 'injuries_pool_live.json')
    errors = Counter()
    scores = []
    by_physio = {}
    for row in staff['staff']:
        raw = bytes.fromhex(row['raw_20_60'])
        for key, index in (('people_mgmt_2e', 0xE), ('physio_30', 0x10), ('sports_sci_31', 0x11)):
            if raw[index] != row[key]:
                errors[key] += 1
        ca = row['ca_da']
        if not 0 <= ca <= 200:
            errors['ca_reference_out_of_domain'] += 1
        def rating(value):
            return max(1, min(20, (value + 2) // 5 if value < 128 else 1))
        physio, people = raw[0x10], raw[0xE]
        score = model.medical_score(physio, people, ca)
        reference = max(1, min(70, (4 * rating(physio) + rating(people)) * (ca // 2) // 100))
        if score != reference:
            errors['score_replay'] += 1
        scores.append(score)
        by_physio.setdefault(rating(physio), []).append(score)
    return {
        'expected_staff_rows': staff['sampled'], 'staff_rows': len(scores), 'staff_population': staff['total'],
        'pool_used': {row['pool_name']: row['used'] for row in pool_rows}, 'mismatches': dict(errors),
        'staff_local_score': describe(scores),
        'staff_local_score_by_physio': {key: describe(items) for key, items in sorted(by_physio.items())},
    }


def arithmetic(targets, constants):
    space = 1 << 32
    starts = [(k * space + 69) // 70 for k in range(71)]
    bins = {k + 30: high - low for k, (low, high) in enumerate(zip(starts, starts[1:]))}
    draws = sorted({draw for low, high in zip(starts, starts[1:]) for draw in (low, high - 1)})
    words = (-32768, -110, -1, 0, 1, 110, 32767)
    def percent(draw):
        return (((70 * draw >> 16) & 0x7F0000) + 0x1E0000) >> 16
    def signed_divide(product):
        fixed = product * 0x51EB851F
        return (fixed >> 37) + int(fixed < 0)
    ratios = [model.medical_random_percent(draw) - percent(draw) for draw in draws]
    word = [model.medical_random_word(draw, value) - signed_divide(percent(draw) * value)
            for draw in draws for value in words]
    ca = np.arange(201)
    base = (100 - ca // 2).astype(np.float32)
    scale = base / constants[0x04C58A78] * constants[0x04C5ED60] + constants[0x04DFD068]
    adjusted = []
    for value in words:
        expected = np.trunc(scale * np.float32(value)).astype(int)
        for index, reference in enumerate(expected):
            adjusted.append(model.medical_flag20_adjustment(index, value, 0, 0) - int(reference))
            adjusted.append(model.medical_flag20_adjustment(index, 0, value, 0x1000) - int(reference))
    moved = []
    for context in range(256):
        for virtual in (0, 14, 15, 127, 255):
            target = targets[context - 12] if 12 <= context <= 43 and (context < 31 or virtual in (0, 14, 255)) else -500
            for current in (-500, -250, -1, 0, 99, 100, 250, 1000):
                for rate in (0, 1, 2, 3, 4, 5, 90):
                    reference = current + max(0, target - current) * min(rate, 4) // 4
                    moved.append(model.jadedness_target(current, context, virtual, targets, rate) - reference)
    raw = range(-32768, 32768)
    errors = {
        'medical_draw': ratios, 'medical_word': word, 'medical_flag20': adjusted, 'jadedness_target': moved,
        'condition_write': [model.daily_condition_write(value) - max(1, min(10000, value)) for value in raw],
        'sharpness_candidate': [model.daily_sharpness_candidate(value) - max(3500, min(10000, value)) for value in raw],
    }
    return {name: describe(items) for name, items in errors.items()}, bins


def main():
    if sys.version_info[:2] != (3, 14):
        raise RuntimeError('Run with py -3.14')
    with DLL.open('rb') as source:
        sha256 = hashlib.file_digest(source, 'sha256').hexdigest()
    image = Image()
    signatures = {f'0x{rva:08X}': image.read(rva, len(bytes.fromhex(value)), (b'.xtext',)).hex() == value
                  for rva, value in SIGNATURES.items()}
    const_bytes = {rva: image.read(rva, 4, (b'.text',)) for rva in CONSTANTS}
    constants = {rva: np.float32(struct.unpack('<f', raw)[0]) for rva, raw in const_bytes.items()}
    targets = struct.unpack('<32i', image.read(0x050AB964, 128, (b'.text',)))
    errors, bins = arithmetic(targets, constants)
    wave1 = audit_wave1()
    snapshots, deltas = {}, {}
    for wave, names in WAVES.items():
        decoded = {name: read_snapshot(CAPTURES / wave / name) for name in names}
        snapshots[wave] = {name: data[0] for name, data in decoded.items()}
        for first, last in ((0, 1), (0, 2), (1, 2)):
            a, b = names[first], names[last]
            deltas[f'{wave}/{a}..{b}'] = pair_snapshots(decoded[a], decoded[b])
    unavailable = []
    for name in model.UNRESOLVED:
        try:
            model.evaluate_engine_endpoint(name)
        except NotImplementedError:
            unavailable.append(name)
    checks = {
        'binary_identity': DLL.stat().st_size == 406938072 and sha256 == EXPECTED_SHA256,
        'instruction_bytes': all(signatures.values()),
        'float_constants': all(const_bytes[rva] == struct.pack('<f', value) for rva, value in CONSTANTS.items()),
        'instruction_replays': all(result['n'] == result['zero'] for result in errors.values()),
        'rng_bins_cover_u32': sum(bins.values()) == 1 << 32 and list(bins) == list(range(30, 100)),
        'wave1_sources': wave1['staff_rows'] == wave1['expected_staff_rows'] == 3000 and not wave1['mismatches']
                         and wave1['pool_used'] == {'PLAYER_AND_MATCH_INJURY': 129, 'PLAYER_INJURY': 130},
        'snapshot_decodes': all(row['eligible'] > 0 and not row['decode_mismatches']
                                for wave in snapshots.values() for row in wave.values()),
        'snapshot_pairing': all(row['matched_uids'] > 0 and row['days'] > 0 and not row['birth_date_mismatches']
                                for row in deltas.values()),
        'unresolved_fail_closed': tuple(unavailable) == model.UNRESOLVED,
        'report_nonempty': bool((HERE / 'REPORT.md').read_text(encoding='utf-8').strip()),
    }
    passed = all(checks.values())
    data = {
        'all_pass': passed, 'artifact_verification_pass': passed, 'exact_engine_closed': False,
        'samples': {'wave1': wave1, 'snapshots': snapshots, 'paired_deltas': deltas, 'instruction_replay_errors': errors,
                    'medical_rng_u32_outcomes_per_bin': bins, 'jadedness_target_table': list(targets)},
        'checks': checks,
        'scope': {'unresolved_endpoints': unavailable, 'native_formula_oracle_comparisons': 0,
                  'native_formula_error_distribution': None, 'instruction_byte_checks': signatures,
                  'snapshot_join': 'Unique raw u32 ID at +0x294 within each wave, canonical layout, vtable and paired birth date checked.',
                  'pool_counts': 'Occupied slots in pool headers.',
                  'comparison': 'Static arithmetic references and independent archived byte decoding.'},
        'binary': {'path': 'bin/game_plugin.dll', 'build': 26797085, 'image_base': f'0x{IMAGE_BASE:X}',
                   'size_of_image': f'0x{image.pe.OPTIONAL_HEADER.SizeOfImage:X}', 'bytes': DLL.stat().st_size,
                   'timestamp': f'0x{image.pe.FILE_HEADER.TimeDateStamp:X}', 'sha256': sha256},
    }
    install_json(HERE / 'verification.json', data)
    for name, result in checks.items():
        print(f'{name} {result}')
    print(f'artifact_verification_pass={passed} exact_engine_closed=False')
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
