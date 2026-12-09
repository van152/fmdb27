"""Verify W5-05 from the on-disk DLL and captures with Python 3.14."""

from __future__ import annotations

import hashlib
import json
import struct
from collections import Counter
from pathlib import Path

import numpy as np
import pefile

import reimpl_training_full as training

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CAP = ROOT / 'captures'
DLL = ROOT / 'bin/game_plugin.dll'
IMAGE_BASE = 0x180000000
EXPECTED_HASH = '4781439443abfb4b8197de03f1bed5b76063c862d014cfe01c5f54d83c9875ee'
ANCHORS = {
    0x2F1F3A3: 'e8f8be7bfe',  # daily call to the training core
    0x16DB793: '3dfb000000',  # jadedness threshold
    0x16DB7CF: '498db7f4010000',  # category byte base
    0x16DBB6F: 'c644243801',  # explicit category selector 1
    0x16DC3D9: '884108',
    0x16DC3E3: '488901',
    0x170BA32: '84c9',
    0x170BBC9: 'b09c',
    0x1722948: '488b8798010000',
    0x1722958: '0fb64006',
    0x2ECDDA3: '49bd09ac010000600000',  # GK exclusion mask
    0x2ECDDF0: '3c0f',
    0x2ECDE18: '4869d1e9a28b2e',  # signed quotient by 11
    0x2ECDE50: '6bd167',  # signed-byte quotient by 5
    0x2ECDE66: '4c8d054b431602',  # category table reference
    0x2ECDF80: '31c9',  # sticky zero on later entries of the row
    0x3776303: '4d8d87f4010000',
    0x3776314: 'e8677a75ff',
    0x3776323: 'e8188d75ff',
    0x37765EA: '410fb78764020000',
    0x37765F9: '410fb78766020000',
    0x176325E: 'e8ed99ffff',
    0x3E6C32E: 'e87d9e80ff',
}


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def histogram(values):
    return {str(key): int(count) for key, count in sorted(Counter(values).items())}


def read_snapshot(path):
    raw = (path / 'players_sample.bin').read_bytes()
    players = {}
    for row in load(path / 'players_sample.json'):
        if row['shift'] != 0:
            continue
        offset = row['bin_offset']
        ptr = int(row['ptr'], 16)
        if offset < 0 or offset + 0x3C8 > len(raw) or row['bin_size'] < 0x3C8 or ptr in players:
            raise ValueError(f'Invalid player record at {path}: {row}')
        players[ptr] = np.frombuffer(raw, dtype=np.uint8, count=0x3C8, offset=offset)
    return load(path / 'meta.json')['current_date_raw'], players


def little_endian(rows, offset, size, signed=False):
    dtype = f'<{"i" if signed else "u"}{size}'
    return rows[:, offset:offset + size].copy().view(dtype).ravel().astype(np.int64)


def snapshot_leg(start, end, excluded):
    date0, before = start
    date1, after = end
    keys = sorted((before.keys() & after.keys()) - excluded)
    a, b = (np.stack([players[key] for key in keys]) for players in (before, after))
    if not np.array_equal(little_endian(a, 0x294, 4), little_endian(b, 0x294, 4)):
        raise ValueError('Player identity changed within a paired snapshot leg')
    age = (date0 >> 16) - little_endian(a, 0x312, 2) - ((date0 & 0x1FF) < (little_endian(a, 0x310, 2) & 0x1FF))
    ca0, ca1 = (little_endian(rows, 0x264, 2) for rows in (a, b))
    pa0, pa1 = (little_endian(rows, 0x266, 2, signed=True) for rows in (a, b))
    ca_delta = ca1 - ca0
    attr = b[:, 0x15F:0x195].astype(np.int16) - a[:, 0x15F:0x195]
    accum0, accum1 = (rows[:, 0x1F4:0x1FD].view(np.int8).astype(np.int16) for rows in (a, b))
    accum_delta = accum1 - accum0
    cohorts = {}
    for lo, hi in ((15, 18), (19, 23), (24, 27), (28, 34), (35, 100)):
        for label, headroom in (('PA>CA', pa0 > ca0), ('PA=CA', pa0 == ca0), ('PA<CA', pa0 < ca0)):
            select = (age >= lo) & (age <= hi) & headroom
            delta = ca_delta[select]
            cohorts[f'{lo}-{hi} {label}'] = {'n': len(delta), 'ca_mean': float(delta.mean()) if len(delta) else None, 'ca_delta_histogram': histogram(delta)}
    return {
        'days': (date1 & 0x1FF) - (date0 & 0x1FF), 'n': len(keys),
        'excluded_perturbed': len((before.keys() & after.keys()) & excluded),
        'ca_delta_histogram': histogram(ca_delta), 'pa_changed': int(np.count_nonzero(pa1 - pa0)),
        'above_pa_before': int(np.count_nonzero(ca0 > pa0)), 'above_pa_after': int(np.count_nonzero(ca1 > pa1)),
        'any_attribute_change': int(np.count_nonzero(np.any(attr != 0, axis=1))),
        'attribute_delta_histogram': histogram(attr.ravel()),
        'attribute_deltas': {name: histogram(attr[:, i]) for i, name in enumerate(training.ATTRIBUTE_NAMES)},
        'attribute_changes_without_endpoint_category_change': int(np.count_nonzero(np.any(attr != 0, axis=1) & ~np.any(accum_delta, axis=1))),
        'category_transitions': {name: histogram(accum_delta[:, i]) for i, name in enumerate(training.CATEGORY_NAMES)},
        'outfield_gk_active_start': int(np.count_nonzero((a[:, 0x150] < 14) & (accum0[:, 1] != -100))),
        'outfield_gk_active_end': int(np.count_nonzero((b[:, 0x150] < 14) & (accum1[:, 1] != -100))),
        'outfield_gk_n_start': int(np.count_nonzero(a[:, 0x150] < 14)),
        'outfield_gk_n_end': int(np.count_nonzero(b[:, 0x150] < 14)),
        'gk20_active_start': int(np.count_nonzero((a[:, 0x150] >= 20) & (accum0[:, 1] != -100))),
        'gk20_n_start': int(np.count_nonzero(a[:, 0x150] >= 20)),
        'out_of_range_category_values': int(sum(np.count_nonzero((x < -100) | (x > 50)) for x in (accum0, accum1))),
        'age_headroom': cohorts,
    }


def replay_row(value, person_id):
    if value == -100:
        return -20
    product = person_id * 0x2E8BA2E9
    quotient = (product >> 33) + int(product < 0)
    residue = person_id - 11 * quotient
    byte = (value + (residue - 3 if value > 0 else 3 - residue)) & 0xFF
    signed = struct.unpack('b', bytes([byte]))[0]
    scaled = signed * 0x67
    sign = (scaled & 0xFFFF) >> 15
    return struct.unpack('b', bytes([((scaled >> 9) + sign) & 0xFF]))[0]


def component_replay(table):
    samples = 0
    errors = Counter()
    for gk in (1, 14, 15, 20):
        for category, row in enumerate(table):
            for person_id in (*range(-10, 11), -(2**31), 2**31 - 1):
                for value in range(-100, 51):
                    inputs = [0] * 9
                    inputs[category] = value
                    expected = [0] * 54
                    if value and (category != 1 or gk >= 15):
                        delta = replay_row(value, person_id)
                        for index in row:
                            bit = index - 22
                            if category != 1 and gk >= 15 and 0 <= bit <= 46 and (0x60000001AC09 >> bit) & 1:
                                delta = 0
                            expected[index - 15] = delta
                    actual = training.category_attribute_deltas(inputs, person_id, gk)
                    errors[max(abs(x - y) for x, y in zip(actual, expected))] += 1
                    samples += 1
    return samples, dict(errors)


def staff_capture():
    data = load(CAP / 'wave1/staff_live_3000.json')
    staff = data['staff']
    raw = [bytes.fromhex(row['raw_20_60']) for row in staff]
    comparisons = {'jpa_2c': 0x2C, 'jpp_2d': 0x2D, 'people_mgmt_2e': 0x2E, 'physio_30': 0x30, 'sports_sci_31': 0x31}
    mismatches = {name: sum(row[name] != blob[offset - 0x20] for row, blob in zip(staff, raw)) for name, offset in comparisons.items()}
    return {
        'n': len(staff), 'metadata_n': data['sampled'], 'raw_window_widths': histogram(map(len, raw)),
        'duplicate_ptrs': len(staff) - len({row['ptr'] for row in staff}), 'field_decode_mismatches': mismatches,
        'ca_histogram': histogram(row['ca_da'] for row in staff),
        'observed_byte_histograms': {f'+0x{offset:02X}': histogram(blob[offset - 0x20] for blob in raw) for offset in range(0x20, 0x40)},
        'observed_star_labels': sum(any('star' in key.lower() for key in row) for row in staff),
    }


def verify():
    checks = {}

    def check(name, passed, detail=None):
        checks[name] = {'pass': bool(passed), 'detail': detail}

    with DLL.open('rb') as binary:
        digest = hashlib.file_digest(binary, 'sha256').hexdigest()
    pe = pefile.PE(str(DLL), fast_load=True)
    binary = {'path': 'bin/game_plugin.dll', 'size': DLL.stat().st_size, 'sha256': digest, 'image_base': hex(pe.OPTIONAL_HEADER.ImageBase)}
    check('binary_identity', binary['size'] == 406_938_072 and digest == EXPECTED_HASH and pe.OPTIONAL_HEADER.ImageBase == IMAGE_BASE)
    mismatches = {hex(rva): pe.get_data(rva, len(bytes.fromhex(code))).hex() for rva, code in ANCHORS.items() if pe.get_data(rva, len(bytes.fromhex(code))).hex() != code}
    check('rva_instruction_bytes', not mismatches, mismatches)
    raw = pe.get_data(training.CATEGORY_TABLE_RVA, 9 * 19)
    raw_rows = [raw[i:i+19] for i in range(0, len(raw), 19)]
    table = tuple(tuple(row[1:1 + row[0]]) for row in raw_rows)
    check('category_table', table == training.CATEGORY_ATTRIBUTE_INDICES and all(row[0] <= 18 and not any(row[1+row[0]:]) for row in raw_rows), [list(row) for row in table])
    pe.close()
    replay_count, errors = component_replay(table)
    check('scratch_transform_instruction_replay', errors == {0: replay_count}, errors)
    check('jadedness_boundaries', all(abs(training.jadedness_multiplier(j) - x) < 1e-7 for j, x in ((-500, 1), (250, 1), (251, .9984), (300, .92), (500, .6), (577, .6))))
    old = training.session_inputs()
    sessions = old['live_training_sessions_59']
    session_summary = {'named_ids': len(old['training_session_name_to_id_62']), 'historical_records': len(sessions), 'historical_unique_session_ids': len({row['session_id'] for row in sessions}), 'records_with_category_weights': sum(bool(row['unit_category_weights']) for row in sessions), 'records_with_target_attributes': sum(bool(row['unit_target_attributes']) for row in sessions)}
    check('historical_session_inputs', session_summary['named_ids'] == 62 and len(sessions) == 59, session_summary)
    check('unresolved_apis_fail_closed', all(raises_unimplemented(func) for func in (training.session_attribute_growth, training.individual_focus_growth, training.settle_attribute_growth, training.full_coach_star)))

    w2 = CAP / 'wave2_dynamic'
    w4 = CAP / 'wave4_fm27'
    p8 = load(w2 / 'perturbations_clean_results.json')
    p46 = load(w2 / 'perturbations_t30_results.json')
    excluded = {int(row['ptr'], 16) for row in p8 + p46}
    ca_probe = [{'day8_ca': row['after']['ca'], 'day8_pa': row['after']['pa'], 'day46_ca': row['after_t30']['ca'], 'day46_pa': row['after_t30']['pa']} for row in p46 if row['group'] == 'CA_REP_BOOST']
    check('historical_ca_pa_intervention', len(ca_probe) == 2 and all(row['day8_ca'] > row['day8_pa'] and row['day46_ca'] == row['day46_pa'] for row in ca_probe), ca_probe)
    baseline = read_snapshot(w2 / 'clean_snap_t0')
    legs = {
        '8': snapshot_leg(baseline, read_snapshot(w2 / 'clean_snap_t1'), excluded),
        '33': snapshot_leg(read_snapshot(w4 / 'snap_t0'), read_snapshot(w4 / 'snap_t_d243'), set()),
        '46': snapshot_leg(baseline, read_snapshot(w2 / 'clean_snap_t30'), excluded),
    }
    check('snapshot_dates_and_counts', all(leg['days'] == int(days) and leg['n'] >= 13_300 for days, leg in legs.items()), {days: leg['n'] for days, leg in legs.items()})
    check('snapshot_gk_and_range', all(leg['outfield_gk_active_start'] == leg['outfield_gk_active_end'] == leg['out_of_range_category_values'] == 0 for leg in legs.values()))
    staff = staff_capture()
    check('staff_capture_and_field_decode', staff['n'] == staff['metadata_n'] == 3000 and staff['raw_window_widths'] == {'64': 3000} and not any(staff['field_decode_mismatches'].values()))
    passed = all(item['pass'] for item in checks.values())
    result = {
        'all_pass': passed, 'artifact_verification_pass': passed, 'exact_engine_closed': False,
        'samples': {'instruction_anchors': len(ANCHORS), 'category_replay_vectors': replay_count, 'snapshot_pairs': {days: leg['n'] for days, leg in legs.items()}, 'staff': staff['n'], 'historical_sessions': len(sessions)},
        'checks': checks,
        'scope': {'closed_components': ['category table and 54-byte scratch projection', 'jadedness multiplier'], 'open_components': ['final session and unit growth weights', 'Additional Focus and Position Role Training', 'attribute writeback and CA/PA engine', 'coach DDM stars, workload and facilities'], 'native_replay': False, 'snapshot_validation': 'paired endpoints, not native per-event outputs', 'all_pass_means': 'artifact checks only'},
        'binary': binary,
        'category_matrix': {'attributes': training.ATTRIBUTE_NAMES, 'categories': training.CATEGORY_NAMES, 'gk_slot_below_15': training.category_matrix(14), 'gk_slot_at_least_15': training.category_matrix(15)},
        'dynamics': legs, 'staff_capture': staff,
    }
    temporary = HERE / 'verification.json.tmp'
    temporary.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    temporary.replace(HERE / 'verification.json')
    print(f'{sum(check["pass"] for check in checks.values())}/{len(checks)} artifact checks passed, exact_engine_closed=false')
    for name, entry in checks.items():
        if not entry['pass']:
            print(f'FAIL {name}: {entry["detail"]}')
    for days, leg in legs.items():
        print(f'{days}d: n={leg["n"]}, PA changes={leg["pa_changed"]}, any attribute change={leg["any_attribute_change"]}, unchanged category endpoints with attribute change={leg["attribute_changes_without_endpoint_category_change"]}')
    return 0 if passed else 1


def raises_unimplemented(func):
    try:
        func()
    except NotImplementedError:
        return True
    return False


if __name__ == '__main__':
    raise SystemExit(verify())
