"""Verify FM27 W5-20 static claims, branch transcriptions and archived observations."""
import hashlib
import json
import struct
import sys
from pathlib import Path

import numpy as np
from capstone.x86 import X86_OP_IMM, X86_OP_MEM, X86_REG_RIP

sys.dont_write_bytecode = True
import reimpl_media_manager_ai as model
from analyze_w5_20 import DLL, Image

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
L3 = '[L3-静态反汇编确认]'
L4 = '[L4-真机动态实锤]'
OPEN = '[待进一步动态验证]'
EXPECTED_HASH = '4781439443abfb4b8197de03f1bed5b76063c862d014cfe01c5f54d83c9875ee'


class Checks:
    def __init__(self):
        self.results = {}

    def record(self, name, level, outcomes):
        outcomes = tuple(map(bool, outcomes))
        self.results[name] = {
            'level': level, 'passed': sum(outcomes), 'tested': len(outcomes),
            'ok': bool(outcomes) and all(outcomes),
        }


def binary_checks(checks):
    image = Image()
    with DLL.open('rb') as source:
        digest = hashlib.file_digest(source, 'sha256').hexdigest()
    report = {
        'level': L3, 'path': DLL.relative_to(ROOT).as_posix(), 'sha256': digest,
        'expected_sha256': EXPECTED_HASH, 'size': DLL.stat().st_size,
        'image_base': hex(image.base), 'python': sys.version.split()[0],
    }
    checks.record('interpreter_and_pe_identity', L3, (
        sys.version_info[:2] == (3, 14), image.base == 0x180000000,
        report['size'] == 406938072, digest == EXPECTED_HASH,
        image.pe.OPTIONAL_HEADER.Magic == 0x20b,
    ))
    entries = {
        0x1605d50: (0x1605d50, 0x16314a5),
        0x159e275: (0x159dee0, 0x159ec30),
        0x15ae6ca: (0x15ada20, 0x15b23e7),
        0x163e450: (0x163e080, 0x163e830),
        0x295b71e: (0x295b090, 0x295bc8f),
        0x185f8ea: (0x185f310, 0x185fc1f),
        0x43fba60: (0x43fba60, 0x43fbba9),
        0x21cbfcb: (0x21cbdd0, 0x21cce37),
    }
    checks.record('exception_table_ranges', L3, (image.fn(site) == bounds for site, bounds in entries.items()))
    report['runtime_ranges'] = {hex(site): list(map(hex, image.fn(site))) for site in entries}

    calls = {
        0x159e275: 0x1605d50, 0x15ae6ca: 0x1605d50, 0x161ea93: 0x1605d50, 0x163e450: 0x1605d50,
        0x1627219: 0x166e970, 0x1628eb4: 0x166e970, 0x16298a3: 0x166e970,
        0x162987a: 0x16aded0, 0x295b736: 0x9e8c40, 0xf19c3c: 0x1d27cf0,
        0x100c521: 0x1d27cf0, 0x156cff2: 0x22b5800, 0x15823e8: 0x22b5800,
    }
    refs = {
        0x295b71e: (0x4f97a09, 'scale_by_interviewee_media_handling'),
        0xa6c3cf: (0x4de4bcd, 'disable_human_managers_sackings'),
        0xa6c3eb: (0x4de4bed, 'disable_ai_managers_sackings'),
        0xe98667: (0x4e1931f, 'last_no_sacking'),
        0xf2ba87: (0x4e1e0aa, 'SHORTLIST_MANAGER_patch_add_in_missing_playing_style_manager_appointment_objectives_to_shortlist'),
        0x1d2ce55: (0x4f24174, 'board_confidence'),
    }
    report['instructions'] = {}
    outcomes = []
    for site, target in calls.items():
        ins = image.ins(site)
        ok = ins.mnemonic == 'call' and ins.operands[0].type == X86_OP_IMM and ins.operands[0].imm == target
        outcomes.append(ok)
        report['instructions'][hex(site)] = {'asm': f'{ins.mnemonic} {ins.op_str}', 'target': hex(target), 'ok': ok}
    checks.record('direct_call_edges', L3, outcomes)
    outcomes = []
    for site, (target, name) in refs.items():
        ins = image.ins(site)
        ok = any(op.type == X86_OP_MEM and op.mem.base == X86_REG_RIP and
                 ins.address + ins.size + op.mem.disp == target for op in ins.operands)
        ok = ok and image.text(target) == name
        outcomes.append(ok)
        report['instructions'][hex(site)] = {'asm': f'{ins.mnemonic} {ins.op_str}', 'target': hex(target), 'string': name, 'ok': ok}
    checks.record('named_rip_references', L3, outcomes)

    slots = {
        0x4c68e58: ('PRESS_CONFERENCE_QUESTION', 0, 8, 0x2919dc0),
        0x4f97578: ('PRESS_CONFERENCE_MANAGER', 8, 8, 0x2956500),
        0x5050c38: ('SET_MANAGER_REPUTATIONS_RULE', 0, 8, 0x43fba60),
        0x4e1e168: ('SHORTLIST_MANAGER', 8, 8, 0xf173e0),
        0x4e254e8: ('JOB_CENTRE_MANAGER', 8, 8, 0x100bf00),
        0x51ee528: ('JOB_SECURITY_FILTER_RULE', 0, 8, 0x41d5db0),
        0x4e746f8: ('JOB_INTERVIEW_MANAGER_CAN_CLAIM_MANAGED_CLUB_THIS_SMALL', 0, 8, 0x3e133a0),
        0x4e74788: ('JOB_INTERVIEW_MANAGER_CAN_CLAIM_MANAGED_CLUB_THIS_LARGE', 0, 8, 0x3e13710),
    }
    report['class_slots'] = {}
    for vt, (name, this_offset, slot, target) in slots.items():
        col = struct.unpack('<Q', image.read(vt - 8, 8))[0] - image.base
        signature, offset, _, td, _, self_rva = struct.unpack('<6I', image.read(col, 24))
        actual = struct.unpack('<Q', image.read(vt + slot, 8))[0] - image.base
        ok = (signature == 1 and offset == this_offset and self_rva == col and
              image.text(td + 16) == f'.?AV{name}@@' and actual == target)
        report['class_slots'][hex(vt)] = {'class': name, 'this_offset': offset, 'slot': hex(slot), 'target': hex(actual), 'ok': ok}
    checks.record('rtti_and_vtable_slots', L3, (row['ok'] for row in report['class_slots'].values()))

    literals = {
        0x4cbdc80: ('f', 0.6), 0x4dfa0a8: ('f', 0.8), 0x4c5d400: ('f', 1.1),
        0x4dfd068: ('f', 0.9), 0x4c8d840: ('d', 1.5), 0x4c58c00: ('d', 0.5),
        0x4dff0f0: ('d', 0.25), 0x4f23d18: ('f', 0.97), 0x4eecee4: ('f', 0.98),
    }
    report['constants'] = {}
    for rva, (fmt, value) in literals.items():
        expected = struct.pack('<' + fmt, value)
        raw = image.read(rva, len(expected))
        report['constants'][hex(rva)] = {'value': struct.unpack('<' + fmt, raw)[0], 'bytes': raw.hex(), 'ok': raw == expected}
    checks.record('binary_constants', L3, (row['ok'] for row in report['constants'].values()))
    board_cases = list(image.read(0x4f44034, 7))
    board_targets = [0x4f45154 + disp for disp in struct.unpack('<15i', image.read(0x4f45154, 60))]
    active = [0, 1, 3, 4, 7, 11, 14]
    checks.record('board_dispatch', L3, (
        board_cases == active,
        [board_targets[i] for i in active] == [0x21cbfed, 0x21cc0a2, 0x21cc1ed, 0x21cc2b4, 0x21cc2dd, 0x21cc023, 0x21cc13d],
        all(addr == 0x21cbfbe for index, addr in enumerate(board_targets) if index not in active),
    ))
    report['board_categories'] = board_cases
    report['board_jump_targets'] = list(map(hex, board_targets))

    operations = {
        0x15ae6d6: ('cmp', 'eax, -1'), 0x162722e: ('setg', 'al'), 0x1627240: ('setle', 'al'),
        0x1628ee9: ('shl', 'dword ptr [rbp + 0x40], 1'),
        0x1629887: ('lea', 'ebx, [rbx + rax*2]'),
        0x185f8ea: ('mov', 'word ptr [rsi + 0xd6], ax'),
        0x185f934: ('mov', 'word ptr [rsi + 0xd6], di'),
        0x185f98b: ('mov', 'word ptr [rsi + 0xd4], r15w'),
        0x185faf2: ('mov', 'word ptr [rsi + 0xd8], r14w'),
        0x43fbaa8: ('mov', 'word ptr [rsi + 0xda], ax'),
        0x43fbaaf: ('mov', 'word ptr [rsi + 0xd6], di'),
        0x43fbb52: ('mov', 'word ptr [rsi + 0xd8], cx'),
        0x43fbb98: ('mov', 'word ptr [rsi + 0xd4], di'),
        0x1d2bd95: ('mov', 'word ptr [rbx + 0xd6], ax'),
        0x1d2be15: ('mov', 'word ptr [rbx + 0xd4], cx'),
    }
    outcomes = []
    for site, expected in operations.items():
        ins = image.ins(site)
        ok = (ins.mnemonic, ins.op_str) == expected
        report['instructions'][hex(site)] = {'asm': f'{ins.mnemonic} {ins.op_str}', 'bytes': ins.bytes.hex(), 'ok': ok}
        outcomes.append(ok)
    checks.record('block_operations', L3, outcomes)
    return report


def arithmetic_checks(checks):
    samples = {}
    quote_rows = []
    for comparison in (-3, 0, 17, 100, 100_000_001):
        for reference in (-100, 0, 25, 167, 120_000_001, 300_000_000):
            cutoff = max(comparison, int(np.float32(reference) * np.float32(.6)))
            for quote in (comparison - 1, comparison, comparison + 1, cutoff, cutoff + 1):
                for flag in (0, 1, 128, 256):
                    active = quote > comparison or bool(flag % 256)
                    first = 0x16283cc if not active else 0x16287bd if quote > cutoff and flag % 256 == 0 else 0x16273be
                    local = 0xc0000001
                    updated = 0x80000002 if active and quote > cutoff else local
                    quote_rows.extend((model.valuation_case4_target(quote, comparison, reference, flag) == first,
                                       model.valuation_second_case(quote, comparison, reference, flag, local) == (not active, updated)))
    checks.record('quote_gates_and_shift', L3, quote_rows)
    third = [(-1, 0, 0, 128, False), (0, 50, 50, 0, True), (0, 50, 51, 0, False),
             (3, 50, 56, 0, True), (3, 50, 57, 2, True), (1, 2147483647, 0, 0, False)]
    checks.record('third_gate_boundaries_and_wrap', L3, (model.valuation_third_case(a, b, q, f) == expected for a, b, q, f, expected in third))
    deltas = ((3249, 14), (3250, 10), (4499, 10), (4500, 7), (6250, 7), (6251, 3), (8500, 3), (8501, 1))
    checks.record('staff_delta_all_cutoffs', L3, (model.adjusted_reputation_delta(old, delta) == expected
        for old, scaled in deltas for delta, expected in ((7, scaled), (0, 0), (-7, -7))))
    callbacks = ((4000, 7, 3999, 4000), (4000, 7, 4001, 4001), (4000, 0, 0, 3200),
                 (4000, -7, 3199, 3200), (4000, -7, 3201, 3201))
    checks.record('staff_callback_guard', L3, (model.current_reputation_after_callback(old, d, observed) == expected
        for old, d, observed, expected in callbacks))
    count = 0
    passed = 0
    for preset in range(10001):
        ca = preset // 50
        for linked_zero in (False, True):
            for observed_ca in (ca, ca // 2, 200):
                base = 50 * observed_ca
                threshold = int(np.float32(base) * np.float32(1.1))
                world = preset if preset <= threshold else threshold
                if preset > threshold and linked_zero:
                    world = max(world, int(np.float32(preset) * np.float32(.9)))
                home = min(max(preset, base // 2), base + base // 4)
                expected = (max(1, min(10000, home)), preset, max(1, min(10000, world)), ca)
                actual = model.preset_manager_reputation(preset, linked_zero, ability_after_callback=observed_ca)
                count += 1
                passed += (actual.home, actual.current, actual.world, actual.ability_before_callback) == expected
    checks.record('preset_rule_grid', L3, (index < passed for index in range(count)))
    matches = ((False, None, 1124, False), (False, None, 1125, True), (False, 2000, 1499, False),
               (True, 2000, 2500, True), (True, 2000, 2501, False), (True, None, 1875, True), (True, None, 1876, False))
    checks.record('interview_history_boundaries', L3, (model.interview_size_match(large, old, target) == expected
        for large, old, target, expected in matches))
    samples['synthetic'] = {'level': L3, 'quote_predicate_results': len(quote_rows), 'preset_rule_combinations': count,
                            'observed_game_decisions': 0}
    return samples


def load_json(path):
    return json.loads(path.read_bytes())


def capture_checks(checks):
    root = ROOT / 'captures' / 'wave2_dynamic'
    snapshots = []
    verified = []
    ranges = []
    for folder_name in ('clean_snap_t0', 'clean_snap_t1', 'clean_snap_t30'):
        folder = root / folder_name
        meta = load_json(folder / 'meta.json')
        rows = load_json(folder / 'players_sample.json')
        data = (folder / 'players_sample.bin').read_bytes()
        base = int(meta['module_base'], 16)
        people = {}
        for row in rows:
            if row['vt_rva'].lower() != '0x50eaaf8' or row['shift'] != 352:
                continue
            off = row['bin_offset'] + 0x280
            valid = (row['bin_size'] >= 0x35e and off + 0xde <= len(data) and
                     struct.unpack_from('<Q', data, off)[0] == base + 0x50eaae0)
            verified.append(valid)
            if valid:
                person = (int(row['ptr'], 16), row['uid'])
                verified.append(person not in people)
                values = struct.unpack_from('<HHHhh', data, off + 0xd4)
                ranges.append(all(0 <= rep <= 10000 for rep in values[:3]) and 0 <= values[3] <= 200 and 0 <= values[4] <= 200)
                people[person] = values
        snapshots.append((meta, people))
    checks.record('archived_hybrid_subobject_identity', L4, verified)
    checks.record('archived_hybrid_field_ranges', L4, ranges)
    base_meta, base_people = snapshots[0]
    paired_windows = []
    for meta, people in snapshots[1:]:
        same_session = (meta['pid'], meta['module_base']) == (base_meta['pid'], base_meta['module_base'])
        common = base_people.keys() & people.keys() if same_session else set()
        paired_windows.append({'from': base_meta['current_date_str'], 'to': meta['current_date_str'],
                               'same_session': same_session, 'matched_pointer_and_uid': len(common),
                               'changed': {name: sum(base_people[key][i] != people[key][i] for key in common)
                                           for i, name in enumerate(('home', 'current', 'world', 'ca', 'pa'))}})
    checks.record('archived_snapshot_timeline', L4, (
        [meta['current_date_str'] for meta, _ in snapshots] == ['2026-d210', '2026-d218', '2026-d256'],
        all(window['matched_pointer_and_uid'] > 0 for window in paired_windows),
    ))
    return {'level': L4, 'source': root.relative_to(ROOT).as_posix(),
            'field_order': ['home', 'current', 'world', 'ca', 'pa'],
            'hybrids_by_date': {meta['current_date_str']: len(people) for meta, people in snapshots},
            'paired_windows': paired_windows, 'labeled_manager_or_press_events': 0}


def main():
    checks = Checks()
    result = {
        'track': 'w5_20_fm27_media_press_social_and_manager_reputation',
        'all_pass': False, 'artifact_verification_pass': False, 'exact_engine_closed': False,
        'samples': {}, 'checks': checks.results, 'binary': {},
        'scope': {
            'confirmed': {'level': L3, 'areas': ['valuation consumer gates', 'staff reputation preset and resolved-delta blocks',
                'job interview history predicates', 'board dispatch and registration references']},
            'open': {'level': OPEN, 'areas': ['question generation and response effects', 'specific match and season event inputs',
                'appointment candidate scoring and selection', 'dismissal thresholds and grace period'],
                'event_input_output_pairs': 0, 'decision_accuracy': None},
        },
    }
    try:
        result['binary'] = binary_checks(checks)
        result['samples'] = arithmetic_checks(checks)
        result['samples']['archived_hybrid_staff'] = capture_checks(checks)
        report = (OUT / 'REPORT.md').read_text(encoding='utf-8')
        checks.record('required_artifacts', L3, (
            len(report.strip()) > 0, all(tag in report for tag in (L3, L4, OPEN)),
            (OUT / 'reimpl_media_manager_ai.py').stat().st_size > 0, Path(__file__).stat().st_size > 0,
        ))
        result['artifact_verification_pass'] = all(row['ok'] for row in checks.results.values())
        result['all_pass'] = result['artifact_verification_pass']
    except Exception as exc:
        result['error'] = f'{type(exc).__name__}: {exc}'
        raise
    finally:
        destination = OUT / 'verification.json'
        staging = destination.with_suffix('.json.tmp')
        staging.write_text(json.dumps(result, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
        staging.replace(destination)
    print(json.dumps({key: result[key] for key in ('all_pass', 'artifact_verification_pass', 'exact_engine_closed')}))
    for name, row in checks.results.items():
        print(f"{name} {row['passed']}/{row['tested']}")
    return 0 if result['artifact_verification_pass'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
