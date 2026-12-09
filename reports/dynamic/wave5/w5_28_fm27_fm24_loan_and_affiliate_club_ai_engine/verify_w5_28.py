"""Recheck W5-28 against named regions in the FM24 and FM27 PE images."""
import argparse
from hashlib import sha256
import json
import math
import platform
import struct
import sys

from capstone.x86_const import X86_OP_IMM, X86_OP_MEM

from reimpl_loan_affiliate_takeover import (
    FUNDING_LEDGER_OFFSETS, FUNDING_MULTIPLIER, PLAYING_TIME_CODES,
    commercial_link_rule, foreign_youth_academy_rule, original_loan_playing_time,
    owner_funding_branch, owner_funding_threshold, takeover_date_branch,
    three_month_loan_rule,
)
from scan_w5_28 import OUT, ROOT, Image, rip_target


STATIC = '[L3-静态反汇编确认]'
PENDING = '[待进一步动态验证]'
# Each machine site is checked after decoding forward from a PE unwind entry.
SITES = {
    24: {
        'playing_time_value': (0x5106746, '0fb6474e'),
        'playing_time_dispatch': (0x5106754, '488d1562cdbf00'),
        'playing_time_invalid_zero': (0x510676c, '31c9'),
        'playing_time_compare': (0x510676e, '38c8'),
        'playing_time_result': (0x5106770, '400f94c7'),
        'playing_time_increment': (0x5106774, '40fec7'),
        'loan_duration_threshold': (0x5116aa1, '66ba5a00'),
        'loan_duration_call': (0x5116aab, 'e8701c23fd'),
        'loan_duration_result': (0x5116ab2, 'fec3'),
        'offer_constructor_table': (0x2a0b519, '488d0568b40703'),
        'offer_constructor_defaults': (0x2a0b5f5, '66c786f8000000ff03'),
        'commercial_flags1': (0x50eee86, 'f6421d10'),
        'commercial_flags2': (0x50eee8e, 'f6421502'),
        'academy_flags': (0x50ef216, '0fb6421c'),
        'academy_mask': (0x50ef21a, '2420'),
        'academy_result': (0x50ef220, '80d301'),
        'takeover_date_multiplier': (0x4bdcc05, 'ba93feffff'),
        'takeover_first_boundary': (0x4bdcc1b, '83f83c'),
        'takeover_second_boundary': (0x4bdcc30, '3db5050000'),
        'takeover_long_branch_call': (0x4bdcc42, 'e8c9cf0000'),
        'takeover_random_range': (0x4bdccc1, '486bcb77'),
        'takeover_dispatch_gate': (0x4bdcd8f, '80f902'),
        'funding_candidate_call': (0x4fc00bf, 'e89c4d30fd'),
        'funding_clamp': (0x4fc01b2, '4881faffffff7f'),
        'funding_convert': (0x4fc01cf, 'f20f2ac0'),
        'funding_multiplier': (0x4fc01d3, 'f20f59051d4f7e00'),
        'funding_truncate': (0x4fc01db, 'f20f2cc0'),
        'funding_compare': (0x4fc01df, '39c3'),
        'funding_skip': (0x4fc01e1, '0f8eb8020000'),
        'funding_mode': (0x4fc01e7, '410fb6473c'),
        'funding_withdraw_news': (0x4fc0277, '488d05fa56c700'),
        'funding_dispatch': (0x4fc0391, 'e84af831fe'),
        'funding_mode_name': (0x22970d1, '488d1515d47b03'),
    },
    27: {
        'playing_time_dispatch': (0x3e1d5a2, '488d0df3843001'),
        'playing_time_compare': (0x3e1d646, '384e56'),
        'playing_time_result': (0x3e1d649, '400f94c6'),
        'playing_time_validity': (0x3e1d64d, '4020c6'),
        'playing_time_increment': (0x3e1d650, '40fec6'),
        'loan_duration_threshold': (0x3e2f510, '66ba5a00'),
        'loan_duration_call': (0x3e2f51a, 'e8e1bfccfd'),
        'loan_duration_result': (0x3e2f521, '40fec6'),
        'offer_constructor_table': (0x26aedc9, None),
        'offer_constructor_defaults': (0x26aee94, '66c78624010000ff03'),
        'commercial_flags1': (0x3e06ffb, 'f6421d10'),
        'commercial_flags2': (0x3e07003, 'f6421502'),
        'academy_flags': (0x3e0741b, '0fb6421c'),
        'academy_mask': (0x3e0741f, '2420'),
        'academy_result': (0x3e07425, '80d301'),
        'takeover_date_multiplier': (0x36fe911, 'ba93feffff'),
        'takeover_first_boundary': (0x36fe92d, '83f83c'),
        'takeover_second_boundary': (0x36fe93b, '3db5050000'),
        'takeover_long_branch_call': (0x36fe945, 'e806ed0000'),
        'takeover_dispatch_gate': (0x36fe955, '80f902'),
        'takeover_dispatch': (0x36fe967, 'e8c4040100'),
        'funding_candidate_call': (0x3a35aa4, 'e82799a3fd'),
        'funding_clamp': (0x3a35b97, '4881f9ffffff7f'),
        'funding_convert': (0x3a35ba7, 'f20f2ac0'),
        'funding_multiplier': (0x3a35bab, 'f20f59050d953c01'),
        'funding_truncate': (0x3a35bb3, 'f20f2cc0'),
        'funding_compare': (0x3a35bb7, '39c3'),
        'funding_skip': (0x3a35bb9, '0f8ece020000'),
        'funding_mode': (0x3a35bbf, '0fb64634'),
        'funding_withdraw_news': (0x3a35c4c, '488d05c5c64a01'),
        'funding_dispatch': (0x3a35d6c, 'e89f8ff3fd'),
        'funding_mode_name': (0x143bfcf, '488d152f71a103'),
    },
}
# (vtable, slot, target), with slot indexes starting at zero.
RTTI_NAMES = {
    'LOAN_OFFER': ((0x5a86988, 0, 0x2a133f0), (0x4f82608, 0, 0x26b7900)),
    'LOAN_OFFER_WITH_ALL_DATA': ((0x5c0c698, 0, 0x4155650), (0x4f0dad8, 0, 0x1a956d0)),
    'PLAYER_LOAN_CONTRACT_HAS_ORIGINAL_AGREED_PLAYING_TIME': ((0x5ae70b8, 1, 0x51066a0), (0x4e79df8, 1, 0x3e1d4f0)),
    'OWN_PLAYER_HAS_OVER_THREE_MONTHS_ON_LOAN_CONTRACT': ((0x5ae4928, 1, 0x5116a10), (0x4e776e8, 1, 0x3e2f480)),
    'PLAYER_LOAN_OFFER_BY_TEAM_HAS_POSITION_TO_USE_RULE': ((0x5ae93b8, 1, 0x510ec20), (0x4e7c178, 1, 0x3e26550)),
    'PLAYER_WANTS_LOAN_TO_FEEDER_CLUB_DUE_TO_NO_WORK_PERMIT': ((0x5ae88b8, 1, 0x510c8e0), (0x4e7b578, 1, 0x3e23d60)),
    'CLUB_CAN_ADD_LOANS_TO_CLUB_LINK': ((0x5add388, 1, 0x50ee9a0), (0x4e6f8c8, 1, 0x3e06a50)),
    'CLUB_CAN_ADD_COMMERCIAL_LINK_TO_CLUB_LINK': ((0x5add488, 1, 0x50eed50), (0x4e6f9c8, 1, 0x3e06e80)),
    'CLUB_CAN_ADD_FOREIGN_YOUTH_ACADEMY_TO_CLUB_LINK': ((0x5add588, 1, 0x50ef0e0), (0x4e6fac8, 1, 0x3e072a0)),
    'CLUB_CAN_ADD_FIRST_OPTION_ON_PLAYERS_TO_CLUB_LINK': ((0x5add508, 1, 0x50eef10), (0x4e6fa48, 1, 0x3e07080)),
    'FEEDER_CLUB_MANAGER': ((0x5ad1cc8, 1, 0x32b6010), (0x4f1b188, 1, 0x1be6bf0)),
    'BOARD_TAKEOVER_MANAGER': ((0x5c879c8, 1, 0x4bdc6c0), (0x5091d78, 1, 0x36fe290)),
    'SUGAR_DADDY_WITHDRAWS_FUNDING_NEWS': ((0x5c35978, 0, 0x41fe560), (0x4ee2318, 0, 0x181ce30)),
    'TRANSFER_EMBARGO_NEWS': ((0x5ad34f8, 0, 0x32eb930), (0x4ee68b8, 0, 0x181ea90)),
}
# Section hashes cover only the loaded ranges used in this audit.
BASELINE = {
    24: (491339776, 0x140000000, 0x67ff9a80, 0x1d807000, (
        'ca7df32e05961ab0c30bfba932502df196fa14c46639ce51683ea243dc837c03',
        '71c2fe7aa85f71aa28fc6aaae14f29bb92e0fc0d0df0dc213f3e4fc255b44e01',
        'a17ca08808190047ef225a08b531851dbdf0d3055eaaa80e0f17c93bb3ab5161',
        '3c54bde55a769ce3fbb0b0cbd0b744dad4cb858a73f371c6d57494c817c399fd',
    )),
    27: (406938072, 0x180000000, 0x6aff57a2, 0x1849a000, (
        '0e3d62e40666a7a8900c17f701b646703734e8949e9edb24febb1333151b128b',
        '01190e5789242a60135c5109b50afabde9a202b2407912a9b3a1e53a7f21fad6',
        '4bdc2e8c8b3e2e96c9fdb89bb5099d8ec7cce6caedcf8f0e116e8c70c8739ad1',
        'cb16169a149dec08311892638264c5bc3201ea5f716b5fc2a453fbdb68c7a78a',
    )),
}
PENDING_ITEMS = (
    'loan_ai_acceptance_monthly_fees_wage_shares_recall_buyouts',
    'loan_playing_time_position_breach_recall_relationship_thresholds',
    'affiliate_commercial_revenue_formula',
    'affiliate_work_permit_decision_and_eligibility_table',
    'affiliate_newgen_nationality_and_facilities',
    'affiliate_free_loan_priority',
    'takeover_owner_status_business_enums_and_buyer_probabilities',
    'takeover_embargo_write_lift_and_transfer_enforcement',
    'three_owner_funding_modes_and_amount_caps',
    'live_business_samples_fm24_fm27',
)


def identify_tables(image, checks):
    result = {}
    for name, by_version in RTTI_NAMES.items():
        vtable, slot, target = by_version[image.version == 27]
        tables = image.rtti('.?AV' + name + '@@')
        match = next((table for table in tables if int(table['vtable'], 16) == vtable), None)
        checks[f'fm{image.version}:rtti:{name}'] = bool(
            match and len(match['slots']) > slot and int(match['slots'][slot], 16) == target)
        result[name] = {'grade': STATIC, 'table': match, 'slot_index': slot, 'target': hex(target)}
    return result


def instruction_sites(image, checks):
    decoded = {}
    result = {}
    for name, (rva, raw) in SITES[image.version].items():
        entry = image.entry(rva)
        if entry is not None and entry not in decoded:
            decoded[entry] = {i.address: i for i in image.instructions(entry, image.functions[entry])}
        ins = decoded.get(entry, {}).get(rva)
        key = f'fm{image.version}:site:{name}'
        checks[key] = ins is not None and (raw is None or ins.bytes.hex() == raw)
        result[name] = None
        if ins is None:
            continue
        row = {'grade': STATIC, 'rva': hex(rva), 'function': hex(entry),
               'bytes': ins.bytes.hex(), 'asm': f'{ins.mnemonic} {ins.op_str}'.strip()}
        target = rip_target(ins)
        if target is not None:
            row['rip_target'] = hex(target)
        if ins.mnemonic.startswith(('call', 'j')) and ins.operands[0].type == X86_OP_IMM:
            row['branch_target'] = hex(ins.operands[0].imm)
        result[name] = row
    return result


def playing_codes(image, table):
    if image.version == 24:
        raw = image.get(table, 22)
        return list(raw), raw.hex(), []
    raw = image.get(table, 88)
    targets = []
    codes = []
    for (offset,) in struct.iter_unpack('<i', raw):
        entry = table + offset
        instructions = list(image.instructions(entry, entry + 4))
        values = {ins.reg_name(ins.operands[0].reg): ins.operands[1].imm for ins in instructions
                  if ins.mnemonic == 'mov' and ins.operands[1].type == X86_OP_IMM}
        if len(instructions) != 2 or values.get('al') != 1 or 'cl' not in values:
            raise ValueError(f'Unexpected playing-time branch at {entry:#x}')
        codes.append(values['cl'])
        targets.append(hex(entry))
    return codes, raw.hex(), targets


def verify_image(version, checks):
    image = Image(version)
    binary = image.binary_record()
    size, base, timestamp, image_size, hashes = BASELINE[version]
    checks[f'fm{version}:pe_header'] = (image.size, image.base, image.timestamp, image.image_size) == (size, base, timestamp, image_size)
    checks[f'fm{version}:range_hashes'] = (
        tuple(x['sha256'] for x in binary['read_ranges'].values()) == hashes)
    sites = instruction_sites(image, checks)
    tables = identify_tables(image, checks)
    prefix = f'fm{version}:'
    offer = int(sites['offer_constructor_table']['rip_target'], 16)
    checks[prefix + 'offer_constructor_rtti_edge'] = offer == int(tables['LOAN_OFFER']['table']['vtable'], 16)
    news = int(sites['funding_withdraw_news']['rip_target'], 16)
    checks[prefix + 'funding_news_rtti_edge'] = news == int(tables['SUGAR_DADDY_WITHDRAWS_FUNDING_NEWS']['table']['vtable'], 16)
    mode_name = int(sites['funding_mode_name']['rip_target'], 16)
    checks[prefix + 'funding_mode_string'] = image.get(mode_name, 12) == b'sugar_daddy\0'
    table = int(sites['playing_time_dispatch']['rip_target'], 16)
    codes, raw, targets = playing_codes(image, table)
    checks[prefix + 'playing_time_codes'] = tuple(codes) == PLAYING_TIME_CODES
    multiplier_site = int(sites['funding_multiplier']['rip_target'], 16)
    multiplier_raw = image.get(multiplier_site, 8)
    multiplier, = struct.unpack('<d', multiplier_raw)
    checks[prefix + 'funding_multiplier'] = multiplier_raw.hex() == '9a9999999999a93f' and multiplier == FUNDING_MULTIPLIER
    start = 0x4fc011f if version == 24 else 0x3a35b04
    stop = int(sites['funding_clamp']['rva'], 16)
    register = 'r15' if version == 24 else 'rsi'
    ledger_instructions = [ins for ins in image.instructions(start, stop)
                           if ins.mnemonic == 'movsxd' and ins.operands[1].type == X86_OP_MEM
                           and ins.reg_name(ins.operands[1].mem.base) == register]
    offsets = tuple(ins.operands[1].mem.disp for ins in ledger_instructions)
    checks[prefix + 'funding_ledger_offsets'] = offsets == FUNDING_LEDGER_OFFSETS[version]
    return binary, {
        'sites': sites, 'rtti': tables,
        'playing_time': {'grade': STATIC, 'table_rva': hex(table), 'raw': raw,
                         'switch_targets': targets, 'codes': codes},
        'funding': {'grade': STATIC, 'constant_rva': hex(multiplier_site),
                    'constant_raw': multiplier_raw.hex(), 'multiplier': multiplier,
                    'ledger_offsets': [hex(offset) for offset in offsets],
                    'ledger_loads': [{'rva': hex(i.address), 'bytes': i.bytes.hex(), 'asm': i.op_str}
                                     for i in ledger_instructions]},
    }


def replay(evidence, checks):
    sampled = {}

    def test(name, cases):
        count = errors = 0
        examples = []
        for args, expected, actual in cases:
            count += 1
            errors += int(expected != actual)
            if len(examples) < 12 or expected != actual:
                if len(examples) < 24:
                    examples.append({'input': args, 'expected': expected, 'actual': actual})
        checks['replay:' + name] = count > 0 and errors == 0
        sampled[name] = {'count': count, 'mismatches': errors, 'examples': examples}

    def playing_cases():
        for version in (24, 27):
            native_codes = evidence[f'fm{version}']['playing_time']['codes']
            for requested in (*range(-1, 25), 1.9, math.nan, math.inf, float(1 << 32) + 1024):
                converted = math.trunc(requested) if math.isfinite(requested) else 0
                index = (converted - 1) % (1 << 32)
                for stored in (*range(256), None):
                    expected = 0
                    if stored is not None:
                        if index < 22:
                            expected = 2 if native_codes[index] == stored else 1
                        else:
                            expected = 2 if version == 24 and stored == 0 else 1
                    yield [version, str(requested), stored], expected, original_loan_playing_time(version, requested, stored)

    test('playing_time', playing_cases())
    test('loan_duration_result', (([x], out, three_month_loan_rule(x)) for x, out in (
        (None, 0), (False, 1), (True, 2), (255, 0), (256, 1))))
    test('commercial_rule', (([a, b], (2, 1, 1, 1)[((a >> 1) & 1) + 2 * ((b >> 4) & 1)],
                             commercial_link_rule(a, b)) for a in range(256) for b in range(256)))
    test('academy_rule', (([a], 2 - ((a >> 5) % 2), foreign_youth_academy_rule(a)) for a in range(256)))
    test('missing_link', ((['commercial'], 0, commercial_link_rule(None, 0)),
                          (['academy'], 0, foreign_youth_academy_rule(None))))
    ledgers = [(n,) * 15 for n in (0, 1, 2, 1000, -1, -2, -1000, 2**31 - 1, -2**31)]
    ledgers += [(n,) + (0,) * 14 for n in (-21, -20, -19, 0, 19, 20, 21)]
    ledgers += [(2**31 - 1, 1) + (0,) * 13, (-2**31, -1) + (0,) * 13]

    def funding_cases():
        for ledger in ledgers:
            total = min(sum(ledger), 2147483647)
            signed = struct.unpack('<i', struct.pack('<I', total % 4294967296))[0]
            expected = int(signed * struct.unpack('<d', bytes.fromhex('9a9999999999a93f'))[0])
            yield list(ledger), expected, owner_funding_threshold(ledger)

    test('funding_threshold', funding_cases())
    test('funding_branch', (([x, 100], expected, owner_funding_branch(x, (100,) + (0,) * 14))
                            for x, expected in ((-1, 'negative_candidate'), (4, 'below_or_equal_threshold'),
                                                (5, 'below_or_equal_threshold'), (6, 'above_threshold'))))
    test('takeover_date_branch', (([n, eligible], expected, takeover_date_branch(n, eligible))
                                  for n, eligible, expected in ((-1, False, 2), (59, True, 2), (60, False, 1),
                                                                (61, True, 0), (1460, True, 0),
                                                                (1461, False, 0), (1461, True, 'long_delay'),
                                                                (1462, True, 'long_delay'))))
    return sampled


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--require-exact', action='store_true', help='exit 2 while engine closure remains open')
    args = parser.parse_args()
    checks = {'python_3_14': sys.version_info[:2] == (3, 14)}
    report = OUT / 'REPORT.md'
    report_data = report.read_bytes() if report.is_file() else b''
    checks['report_present'] = bool(report_data.strip())
    checks['report_contains_scope'] = all(term.encode('utf-8') in report_data for term in (
        STATIC, PENDING, 'exact_engine_closed', 'FM24', 'FM27'))
    binary, evidence = {}, {}
    errors = []
    for version in (24, 27):
        key = f'fm{version}'
        try:
            binary[key], evidence[key] = verify_image(version, checks)
        except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError, AssertionError, struct.error) as exc:
            checks[key + ':evidence_read'] = False
            errors.append(f'{key}: {type(exc).__name__}: {exc}')
    samples = replay(evidence, checks) if len(evidence) == 2 else {}
    pending = {name: PENDING for name in PENDING_ITEMS}
    exact = not pending
    artifact_pass = all(checks.values())
    truth = ROOT / 'docs' / 'TRUTH_TABLE.md'
    result = {
        'all_pass': artifact_pass and exact,
        'artifact_verification_pass': artifact_pass,
        'exact_engine_closed': exact,
        'samples': {'static_replay': samples, 'live_business_runs': {'fm24': 0, 'fm27': 0}},
        'checks': checks,
        'scope': {'address_convention': 'PE RVA in both images', 'python': platform.python_version(),
                  'truth_table': 'docs/TRUTH_TABLE.md', 'truth_table_sha256': sha256(truth.read_bytes()).hexdigest(),
                  'excluded_pe_sections': ['.arch'], 'full_binary_sha256_recomputed': False,
                  'report_sha256': sha256(report_data).hexdigest(), 'pending': pending},
        'binary': binary,
        'evidence': evidence,
        'errors': errors,
    }
    destination = OUT / 'verification.json'
    temporary = destination.with_suffix('.json.tmp')
    temporary.write_text(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + '\n', encoding='utf-8')
    temporary.replace(destination)
    print(f'{destination.name} {destination.stat().st_size} bytes, {sum(checks.values())}/{len(checks)} artifact checks, '
          f'artifact_verification_pass={artifact_pass}, exact_engine_closed={exact}, all_pass={result["all_pass"]}')
    for error in errors:
        print(error)
    for name, passed in checks.items():
        if not passed:
            print(f'FAIL {name}')
    if not artifact_pass:
        return 1
    return 2 if args.require_exact and not exact else 0


if __name__ == '__main__':
    raise SystemExit(main())
