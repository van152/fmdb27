"""Recheck bounded W5-32 binary evidence and write verification.json."""

import hashlib
import json
import struct
import sys

from inspect_w5_32 import HERE, ROOT, Image
from reimpl_ai_selection_rotation import (
    SELECTOR_RVA,
    SLOT_SENTINEL,
    fm27_nrot_writeback,
    fm27_selected_slot_score,
    signed_byte,
)

BUILDS = {
    'FM27': {
        'fingerprint': (406938072, '0x180000000', '0x6aff57a2', 0,
                        'e645bc5ab54584b714d89f04a5d34e203425aa7ffaabadec0f9d9d240fc23141'),
        'name': (0x39A4563, 0x50D231E, 'static SQUAD_SELECTOR::select_squad_of_players'),
        'source': (0x39A455C, 0x50D234D, 'select_squad.cpp'),
        'calls': (0xD81D29, 0x149B782, 0x1FD3231, 0x233EE29, 0x28A7DCB, 0x28B850C,
                  0x2A3EC7C, 0x2A3F4D2, 0x331EBE9, 0x38289C7, 0x39A1956, 0x453E257, 0x4540C78),
        'sentinel': 0x39A0B74,
    },
    'FM24': {
        'fingerprint': (491339776, '0x140000000', '0x67ff9a80', 1,
                        '7d844bec5b9eaece43efcbfaf99a6d7bd253ba962f5e04832a6733e3ad2bf1cf'),
        'name': (0x4C43184, 0x5C887E7, 'select_squad_of_players'),
        'source': (0x4C4317D, 0x5C887FF, 'select_squad.cpp'),
        'calls': (0x2BD13FD, 0x2CC3FE8, 0x31E0E44, 0x35E32BC, 0x35E3BD8, 0x3A034CB,
                  0x4B10BF8, 0x4B22218, 0x4C0D48E, 0x4C406CD, 0x5134A55, 0x5197C8F, 0x519A6B7),
        'sentinel': 0x4C3FAA4,
    },
}
SCOPE = {
    'address_convention': 'RVA without image base or ASLR in both builds',
    'arch_payload_read': False,
    'verified': ['selector entries and direct call anchors', 'slot output sentinel in both builds',
                 'FM27 selected-slot score export and Nrot field IO', 'playing-time string anchors'],
    'unresolved': ['starting XI and bench scoring weights and ranking',
                   'Nrot scheduling consumer, competition priority, and youth promotion',
                   'playing-time tiers, windows, complaints and transfer requests',
                   'cross-generation engine constants for unresolved paths'],
    'new_native_paired_decisions': 0,
}


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def code(image, rva, expected_hex):
    expected = bytes.fromhex(expected_hex)
    raw = image.at(rva, len(expected))
    instructions = list(image.cs.disasm(raw, rva))
    require(raw == expected and b''.join(ins.bytes for ins in instructions) == raw,
            f'{image.game} instruction bytes at {rva:#x}')
    return instructions


def string_ref(image, site, target, text, mnemonic='lea'):
    ins = next(image.cs.disasm(image.at(site, 15), site, count=1))
    require(ins.mnemonic == mnemonic and '[rip ' in ins.op_str, f'{site:#x} RIP reference')
    displacement, = struct.unpack('<i', ins.bytes[-4:])
    require(site + ins.size + displacement == target, f'{site:#x} reference target')
    name = image.at(target, 256).split(b'\0', 1)[0].decode('ascii')
    require(text in name, f'{target:#x} reference text')
    return {'rva': hex(site), 'target_rva': hex(target), 'text': name}


def direct_call(image, site, target):
    raw = image.at(site, 5)
    ins = next(image.cs.disasm(raw, site, count=1))
    require(raw[0] == 0xE8 and ins.mnemonic == 'call' and ins.size == 5 and
            site + 5 + struct.unpack('<i', raw[1:])[0] == target and image.func(site),
            f'{image.game} call {site:#x} -> {target:#x}')


def verify_selector(image, build):
    entry = SELECTOR_RVA[image.game]
    bounds = image.func(entry)
    require(bounds and bounds[0] == entry, f'{image.game} selector range')
    for ref in (build['name'], build['source']):
        require(image.func(ref[0]) == bounds, f'{image.game} selector string ownership')
    for site in build['calls']:
        direct_call(image, site, entry)
    sentinel = code(image, build['sentinel'], 'b8 bb b0 f0 ff')[0]
    value, = struct.unpack('<i', sentinel.bytes[1:])
    require(value == SLOT_SENTINEL == -1_003_333, 'shared slot sentinel')
    return {'function_rva_range': [hex(rva) for rva in bounds],
            'name': string_ref(image, *build['name']), 'source': string_ref(image, *build['source']),
            'call_rvas': [hex(site) for site in build['calls']],
            'sentinel_rva': hex(sentinel.address), 'sentinel': value}


def verify_fm27(image):
    read = code(image, 0x1866D4E, '41 81 ff 74 6f 72 4e 0f 85 a5 10 00 00 0f be b3 27 ff ff ff')
    require(read[-1].mnemonic == 'movsx', 'signed Nrot getter')
    writer = code(image, 0x18635AB, '41 81 ff 74 6f 72 4e 0f 84 72 13 00 00')
    require(writer[-1].op_str == '0x186492a', 'Nrot writer target')
    code(image, 0x186492A, '48 8b 0b 48 8b 01 48 89 da ff 50 40')
    clamp = code(image, 0x1864936, '3c 02 b9 01 00 00 00 0f 4d c8 80 f9 14 b8 14 00 00 00 0f 4c c1 88 87 27 ff ff ff')
    code(image, 0x2FA4908, '81 fa 72 73 44 4e 0f 85 4f 0a 00 00 0f be 79 1f')
    low_bound = clamp[0].bytes[-1]
    low_default = int.from_bytes(clamp[1].bytes[1:], 'little')
    high_bound = clamp[3].bytes[-1]
    high_default = int.from_bytes(clamp[4].bytes[1:], 'little')
    for raw in range(256):
        al, = struct.unpack('<b', bytes([raw]))
        require(signed_byte(raw) == al, f'sign extension {raw}')
        ecx = al if al >= low_bound else low_default
        eax = ecx if ecx < high_bound else high_default
        require(fm27_nrot_writeback(raw) == eax, f'Nrot clamp {raw}')

    gate = code(image, 0x39A0A96, '40 38 bd 36 02 00 00 0f 86 d1 00 00 00 48 8b 85 d0 01 00 00 42 80 3c 38 00 0f 84 bf 00 00 00 42 8b 44 38 f9')
    require(gate[1].mnemonic == 'jbe' and gate[4].mnemonic == 'je' and
            gate[1].op_str == gate[4].op_str == '0x39a0b74', 'slot gate branch targets')
    code(image, 0x39A0ABA, '48 8b 8d 90 04 00 00 42 89 04 21')
    sentinel = code(image, 0x39A0B74, 'b8 bb b0 f0 ff e9 3c ff ff ff')
    require(sentinel[1].op_str == '0x39a0aba', 'slot sentinel writeback path')
    marker_compare = gate[3].bytes[-1]
    sample_score = -(1 << 31)
    for bound in range(256):
        for slot in range(256):
            for marker in (0, 1, 128, 255):
                carry_or_zero = bound < slot or bound == slot
                expected = SLOT_SENTINEL if carry_or_zero or marker == marker_compare else sample_score
                require(fm27_selected_slot_score(bound, slot, marker, sample_score) == expected,
                        f'slot branch {bound}, {slot}, {marker}')
    for score in (-1, 0, 1, (1 << 31) - 1):
        require(fm27_selected_slot_score(11, 10, 1, score) == score, 'signed score retained')
    return {'fm27_nrot_signed_byte_cases': 256, 'fm27_nrot_clamp_cases': 256,
            'fm27_slot_gate_cases': 256 * 256 * 4 + 4}


def prior_sample():
    directory = ROOT / 'wave3' / 'w3_a2_oi_ai_counter_tactics'
    raw = json.loads((directory / 'oi_ai_counter_rva_chain.json').read_text(encoding='utf-8'))
    verification = json.loads((directory / 'verification.json').read_text(encoding='utf-8'))
    stats = raw['dynamic']['Nrot']
    require(stats['n'] == verification['Nrot_n'] == 3000, 'W3-A2 sample count')
    report = (directory / 'REPORT.md').read_text(encoding='utf-8')
    require('| `Nrot`，职员样本 | 3000 / 3000 | 1–20 | 11 | 10.472 |' in report, 'W3-A2 report distribution')
    return {'track': 'W3-A2', 'stats': stats}


def main():
    result = dict(all_pass=False, artifact_verification_pass=False, exact_engine_closed=False,
                  samples={}, checks={}, scope=SCOPE, binary={})
    try:
        require(sys.version_info[:2] == (3, 14), 'run with py -3.14')
        result['checks']['python'] = sys.version.split()[0]
        for game, build in BUILDS.items():
            image = Image(game)
            try:
                fingerprint = image.fingerprint()
                result['binary'][game] = fingerprint
                fields = ('size', 'image_base', 'timestamp', 'excluded_section_count', 'sha256_allowed_sections')
                require(tuple(fingerprint[field] for field in fields) == build['fingerprint'], f'{game} binary identity')
                result['checks'][f'{game}_selector'] = verify_selector(image, build)
                if game == 'FM27':
                    result['samples'].update(verify_fm27(image))
                    for site in (0x39A3218, 0x39A40CE, 0x39A4776):
                        direct_call(image, site, 0x39A58B0)
                    result['checks']['FM27_rules'] = string_ref(image, 0x39A63A6, 0x50D2485,
                                                              'SQUAD_SELECTOR::check_squad_selection_rules')
                    result['checks']['FM27_playing_time'] = [
                        string_ref(image, 0x1203A5, 0x50AB22B, 'simatchshared::TSF_AGREED_PLAYING_TIME'),
                        string_ref(image, 0x2559BA3, 0x4F6CC12, 'expected_playing_time', 'movups'),
                    ]
                else:
                    code(image, 0x4C3FAA9, '41 89 44 35 00')
                    result['checks']['FM24_squad_rotation'] = string_ref(image, 0x2320CC2, 0x5A569CE, 'Squad Rotation')
                    result['checks']['FM24_playing_time'] = [
                        string_ref(image, 0x27A8ADB, 0x5A76ED6, 'PERSON_PC_ITEM_TSF_AGREED_PLAYING_TIME'),
                        string_ref(image, 0x1E735D, 0x55F3E7C, 'PLAYING_TIME_HAPPINESS_WIDGET'),
                        string_ref(image, 0x1E756D, 0x55F4178, 'PLAYING_TIME_EXPECTATIONS_WIDGET'),
                    ]
                    code(image, 0x1E7364, 'ba 77 48 54 50')
                    code(image, 0x1E7574, 'ba 77 45 54 50')
            finally:
                image.file.close()
        result['samples']['prior_dynamic_nrot'] = prior_sample()
        report = (HERE / 'REPORT.md').read_text(encoding='utf-8')
        for term in ('0x399F490', '0x4C3E950', '-1,003,333', 'exact_engine_closed',
                     '[L3-静态反汇编确认]', '[L4-真机动态实锤]', '[待进一步动态验证]'):
            require(term in report, f'report missing {term}')
        result['checks']['artifact_sha256'] = {
            name: hashlib.sha256((HERE / name).read_bytes()).hexdigest()
            for name in ('REPORT.md', 'reimpl_ai_selection_rotation.py', 'verify_w5_32.py', 'inspect_w5_32.py')
        }
        result['artifact_verification_pass'] = result['all_pass'] = True
    except Exception as error:
        result['error'] = f'{type(error).__name__}: {error}'

    target = HERE / 'verification.json'
    temporary = target.with_suffix('.json.tmp')
    temporary.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    temporary.replace(target)
    print(json.dumps({key: result[key] for key in ('all_pass', 'artifact_verification_pass', 'exact_engine_closed')}))
    if not result['all_pass']:
        print(result['error'], file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
