"""Rebuild the W5-27 binary evidence and run the reference arithmetic checks."""

import argparse
import hashlib
import itertools
import json
import math
from pathlib import Path
import random
import runpy
import statistics
import struct
import sys

from reimpl_qme_engine import (
    MT19937, fm27_rating_fixed_block, normalized_attribute, poisson_branch,
    poisson_reference, rating_writeback, strength_compare,
)

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
PRIOR = ROOT / 'wave4/w4_05_fm24_match_engine_oi_momentum_vs_fm27'
EXPECTED_HASHES = {
    24: 'e1059eee82fa7832188831521a3fa633ec3260dd98d03da48b16661147e3ab48',
    27: '4781439443abfb4b8197de03f1bed5b76063c862d014cfe01c5f54d83c9875ee',
}
L3 = '[L3-静态反汇编确认]'
L4 = '[L4-真机动态实锤]'
PENDING = '[待进一步动态验证]'

# Addresses throughout this audit are RVAs in the two hashed binaries.
BUILDS = {
    24: {
        'entry': 0x5143830, 'strength': 0x5499940, 'strength_end': 0x5499A8E,
        'strength_fields': (0x5499968, 0x5499971, 0x5499983, 0x5499997, 0x549999A, 0x549999D, 0x54999A1),
        'aggregate': 0x5497AF0,
        'score_finalization': 0x549B850, 'player_processor': 0x54A2560,
        'poisson': 0x52F7150, 'normal': 0x52F7620, 'mt': 0x12486C0,
        'lambda_branch': (0x52F720E, 0x52F7216, 0x52F721B),
        'small_loop': (0x52F72D8, 0x52F72DE, 0x52F72E2),
        'large_loop': (0x52F7494, 0x52F74CB, 0x52F74CF),
        'normal_init': (0x52F7655, 0x52F765D),
        'path_edges': ((0x34F3B50, 0x5143830), (0x51438E5, 0x5497E20),
                       (0x51438EE, 0x5497E20), (0x51438F7, 0x5499940),
                       (0x5143903, 0x5499940), (0x5143CDE, 0x5497AF0),
                       (0x5143CEF, 0x5497AF0), (0x514930B, 0x549B850),
                       (0x5149316, 0x549B850), (0x549B8FA, 0x54A2560),
                       (0x52F76CC, 0x52F7750), (0x52F77A3, 0x12486C0)),
        'setup_ref': (0x34F3BCD, 0x5AF783B),
        'injury_text': (0x5AD9099, b'QUICK_MATCH_INJURY_COUNT'),
        'stats_ref': (0x43A985D, 0x5C4A0BC),
        'factors': (0x5143947, 0x5143A31, 0x51455D3, 0x51457F5,
                    0x514584D, 0x5145855, 0x5145866, 0x51459D9, 0x5145B3C),
    },
    27: {
        'entry': 0x39F5F20, 'strength': 0x4553610, 'strength_end': 0x4553762,
        'strength_fields': (0x4553635, 0x455363E, 0x4553649, 0x4553661, 0x4553664, 0x4553667, 0x455366A),
        'aggregate': 0x4551770,
        'score_finalization': 0x45552A0, 'player_processor': 0x455B9D0,
        'poisson': 0x4575B40, 'normal': 0x45760C0, 'mt': 0x37CEAA0,
        'lambda_branch': (0x4575BDF, 0x4575BE7, 0x4575BEB),
        'small_loop': (0x4575CCF, 0x4575CD6, 0x4575CDA),
        'large_loop': (0x4575EE5, 0x4575F28, 0x4575F2D),
        'normal_init': (),
        'path_edges': ((0xE09B9D, 0x39F5F20), (0x39F5FD5, 0x4551AA0),
                       (0x39F5FDE, 0x4551AA0), (0x39F5FE7, 0x4553610),
                       (0x39F5FF3, 0x4553610), (0x39F6494, 0x4551770),
                       (0x39F64A4, 0x4551770), (0x39FB3F4, 0x45552A0),
                       (0x39FB3FF, 0x45552A0), (0x4555339, 0x455B9D0),
                       (0x455BDCA, 0x455F450), (0x455BE48, 0x455F330),
                       (0x455F394, 0x455F450), (0x455F4AE, 0x3ADF230),
                       (0x457617D, 0x4566110), (0x456619D, 0x37CEAA0)),
        'setup_ref': (0xE09C0E, 0x4E0C957),
        'injury_text': (0x50357DF, b'/GAME/INJURIES/QUICK_MATCH_INJURY_COUNT'),
        'stats_ref': (0x4C2C825, 0x50E0E98),
        'factors': (0x39F6031, 0x39F6111, 0x39F7B4F, 0x39F7CE1,
                    0x39F7D32, 0x39F7D3A, 0x39F7D47, 0x39F7E75, 0x39F7F85),
    },
}
FACTOR_VALUES = (1.35, 1.25, 1.15, 0.375, 0.5, 1.2, 0.6, 1.15, 1.25)
RATING_SITES = {
    0x455BAFC: ('mov', '0x1900'),
    0x455D7A1: ('imul', '0xfffffda8'),
    0x455D7C8: ('imul', '0x15e'),
    0x455D7D9: ('imul', '0xffffff38'),
    0x455D7ED: ('imul', '0xfffffd12'),
    0x455D80E: ('imul', '0xfffffc7c'),
}
BLOCKERS = {
    'background_fixture_dispatch_and_mode_share': '缺少有引擎模式和赛事标签的后台样本，95% 前提未测。',
    'starting_elevens_and_team_rates': '局部双方聚合与强弱门控已定位，首发 CA、阵型、战术、士气、体能到双方 λ 的值流尚未闭合。',
    'home_advantage_and_cross_version_rate_delta': '已比较局部常量，缺少将本地系数绑定到主场乘数或比分率的证据。',
    'team_goals_and_sampler_seed': '分布类 Poisson 与 Normal 已定位，比分是否使用该 Poisson 对象及种子的生成尚未闭合。',
    'scorer_assist_penalty_weights': '缺少权重槽到射手、助攻者及点球主罚者的事件写回映射。',
    'yellow_red_and_injuries': '已识别犯规相关属性及伤病诊断类型，缺少转牌、伤病发生与严重程度的计算。',
    'full_match_rating_both_versions': 'FM27 有固定系数和双字段写回，跨代完整评分事件语义和 UI 比例仍缺原生对照。',
    'league_table_commit': '赛事提交、积分与同分排序的写回链有待定位；尚未验证各赛事规则。',
    'paired_native_oracle': '无具备双方输入、随机状态和逐事件输出的 FM24/FM27 配对比赛样本。',
}


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def row(ins):
    return [hex(ins.address), ins.bytes.hex(), ins.mnemonic, ins.op_str]


class Decode:
    def __init__(self, image):
        self.image = image
        self.cache = {}

    def function(self, start):
        if start not in self.cache:
            self.cache[start] = {ins.address: ins for ins in self.image.dis(start, self.image.functions[start])}
        return self.cache[start]

    def at(self, address):
        start = self.image.entry(address)
        if start is None:
            raise ValueError(f'RVA {address:#x} has no function boundary')
        return self.function(start)[address]

    def range(self, first, last):
        start = self.image.entry(first)
        return [row(ins) for address, ins in self.function(start).items() if first <= address < last]


def audit_binary(version, helpers, checks):
    im = helpers['Image'](version)
    rip = helpers['rip']
    dis = Decode(im)
    spec = BUILDS[version]
    prefix = f'fm{version}_'
    fingerprint = digest(im.path)
    checks[prefix + 'binary_sha256'] = fingerprint == EXPECTED_HASHES[version]
    funcs = ('entry', 'strength', 'aggregate', 'score_finalization', 'player_processor', 'poisson', 'normal', 'mt')
    unwind_funcs = tuple(key for key in funcs if key != 'strength')
    checks[prefix + 'function_entries'] = all(im.entry(spec[key]) == spec[key] for key in unwind_funcs)
    leaf_start, leaf_end = spec['strength'], spec['strength_end']
    leaf = {ins.address: ins for ins in im.dis(leaf_start, leaf_end + 1)}
    field_ins = [leaf[address] for address in spec['strength_fields']]
    marker, value = ('0x15b', '0x150') if version == 24 else ('0x163', '0x158')
    checks[prefix + 'strength_leaf_and_fields'] = (
        im.entry(leaf_start) is None and leaf[leaf_end].mnemonic == 'int3'
        and sum(ins.mnemonic == 'ret' for ins in leaf.values()) == 2
        and all(ins.mnemonic != 'call' for ins in leaf.values())
        and [ins.mnemonic for ins in field_ins] == ['cmp', 'movsx', 'imul', 'add', 'inc', 'imul', 'movzx']
        and all(fragment in ins.op_str for fragment, ins in zip(
            (marker + '], 1', value + ']', '0x2e8ba2e9', '+ 0x68]', '+ 0x6c]', '0x37', '+ 0x84]'),
            field_ins, strict=True))
        and sum(ins.mnemonic == 'movabs' and '0x5851f42d4c957f2d' in ins.op_str for ins in leaf.values()) == 2
        and sum(ins.mnemonic == 'shr' and ins.op_str.endswith(', 0x20') for ins in leaf.values()) == 2
    )
    evidence = {
        'functions': {key: [hex(spec[key]), hex(im.functions[spec[key]])] for key in unwind_funcs},
        'strength_leaf': {'range': [hex(leaf_start), hex(leaf_end)],
                          'boundary': 'Direct call target through terminal padding',
                          'instructions': [row(ins) for ins in leaf.values()]},
        'calling_edges': [], 'distribution_rtti': {}, 'factors': [],
    }
    for site, target in spec['path_edges']:
        ins = dis.at(site)
        checks[f'{prefix}call_{site:x}'] = ins.mnemonic == 'call' and ins.op_str == hex(target)
        evidence['calling_edges'].append(row(ins))

    for tag, expected in (('setup_ref', b'QUICK_MATCH_SETUP_HELPER'),
                          ('stats_ref', b'qme_stat_relevant_attribute_data')):
        site, target = spec[tag]
        ins = dis.at(site)
        checks[prefix + tag] = rip(ins) == target and im.get(target, len(expected) + 1) == expected + b'\0'
        evidence[tag] = [row(ins), hex(target), expected.decode()]

    injury_at, injury_text = spec['injury_text']
    injury_rtti = im.rtti('INJURY_INFO@siquickmatch')
    checks[prefix + 'injury_identity'] = (
        im.get(injury_at, len(injury_text) + 1) == injury_text + b'\0'
        and any(im.entry(slots[0]) == slots[0] for _, _, _, slots in injury_rtti)
    )
    evidence['injury'] = {'text_rva': hex(injury_at), 'text': injury_text.decode(),
                          'rtti': [[hex(td), hex(col), hex(vt), hex(slots[0])] for td, col, vt, slots in injury_rtti]}
    for tag in ('poisson', 'normal'):
        rtti = im.rtti(tag.upper() + '_DISTRIBUTION@simatchshared')
        checks[prefix + tag + '_virtual_slot'] = any(slots[1] == spec[tag] for _, _, _, slots in rtti)
        evidence['distribution_rtti'][tag] = [[hex(td), hex(col), hex(vt), hex(slots[1])] for td, col, vt, slots in rtti]

    load, compare, branch = (dis.at(address) for address in spec['lambda_branch'])
    target = rip(load)
    threshold = struct.unpack('<d', im.get(target, 8))[0]
    checks[prefix + 'poisson_split'] = threshold == 12.0 and compare.mnemonic == 'ucomisd' and branch.mnemonic in ('ja', 'jbe', 'jae', 'jb')
    evidence['poisson_split'] = {'rva': hex(target), 'value': threshold, 'instructions': [row(ins) for ins in (load, compare, branch)]}
    small = [dis.at(address) for address in spec['small_loop']]
    large = [dis.at(address) for address in spec['large_loop']]
    checks[prefix + 'poisson_small_product'] = [ins.mnemonic for ins in small[:2]] == ['mulsd', 'ucomisd'] and small[-1].mnemonic.startswith('j') and int(small[-1].op_str, 16) < small[0].address
    checks[prefix + 'poisson_large_acceptance'] = [ins.mnemonic for ins in large] == ['mulsd', 'mulsd', 'ucomisd'] and math.isclose(struct.unpack('<d', im.get(rip(large[0]), 8))[0], 0.9)
    evidence['poisson_product_loop'] = list(map(row, small))
    evidence['poisson_large_candidate'] = list(map(row, large))
    mt = [ins for ins in dis.function(spec['mt']).values() if any(mask in ins.op_str for mask in ('0x9908b0df', '0x9d2c5680', '0xefc60000'))]
    initialization = [ins for ins in dis.function(spec['normal']).values() if '0x6c078965' in ins.op_str or '0x270' in ins.op_str]
    checks[prefix + 'mt_twist_temper'] = all(any(mask in ins.op_str for ins in mt) for mask in ('0x9908b0df', '0x9d2c5680', '0xefc60000'))
    checks[prefix + 'mt_seed'] = all(any(value in ins.op_str for ins in initialization) for value in ('0x6c078965', '0x270'))
    evidence['normal_mt'] = [row(ins) for ins in initialization + mt]

    for site, expected in zip(spec['factors'], FACTOR_VALUES, strict=True):
        ins = dis.at(site)
        fmt = '<d' if ins.mnemonic.endswith('sd') else '<f'
        target = rip(ins)
        value = struct.unpack(fmt, im.get(target, struct.calcsize(fmt)))[0]
        checks[f'{prefix}coefficient_{site:x}'] = ins.mnemonic in ('mulss', 'mulsd') and math.isclose(value, expected, rel_tol=1e-7)
        evidence['factors'].append({'instruction': row(ins), 'rva': hex(target), 'value': value, 'encoding': fmt})

    entry = dis.function(spec['entry'])
    evidence['entry_instruction_count'] = len(entry)
    evidence['entry_indirect_calls'] = [row(ins) for ins in entry.values() if ins.mnemonic == 'call' and not ins.op_str.startswith('0x')]
    evidence['entry_direct_sampler_calls'] = [row(ins) for ins in entry.values() if ins.mnemonic == 'call' and ins.op_str in (hex(spec['poisson']), hex(spec['normal']))]
    aggregate = spec['aggregate']
    evidence['aggregate_tail'] = dis.range(max(aggregate, im.functions[aggregate] - 0x260), im.functions[aggregate])

    if version == 27:
        for site, (mnemonic, operand) in RATING_SITES.items():
            ins = dis.at(site)
            signed_operand = f'-0x{(1 << 32) - int(operand, 16):x}' if operand.startswith('0xffff') else operand
            checks[f'{prefix}rating_{site:x}'] = ins.mnemonic == mnemonic and (operand in ins.op_str or signed_operand in ins.op_str)
        score_window = dis.range(0x455D79A, 0x455D8BD)
        checks[prefix + 'rating_writebacks'] = all(
            any(mnemonic == 'mov' and operands.startswith(typ) and offset in operands.split(',')[0]
                for _, _, mnemonic, operands in score_window)
            for typ, offset in (('byte ptr', '+ 0xb7]'), ('word ptr', '+ 0x86]'))
        )
        evidence['rating_baseline'] = row(dis.at(0x455BAFC))
        evidence['rating_fixed_branch'] = score_window
    else:
        evidence['normal_runtime_sites'] = [row(dis.at(address)) for address in spec['normal_init']]

    binary = {'file': im.path.relative_to(ROOT).as_posix(), 'bytes': im.path.stat().st_size,
              'sha256': fingerprint, 'imagebase': hex(im.base), 'main_code_rva': hex(im.codeva)}
    return binary, evidence


def audit_prior(checks):
    truth = ROOT / 'docs/TRUTH_TABLE.md'
    text = truth.read_text(encoding='utf-8-sig')
    checks['authority_poisson_and_mt'] = any(all(name in line for name in ('MT19937', 'Poisson', '12.0', 'W3-A5', 'W4-05')) for line in text.splitlines())
    capture = ROOT / 'captures/wave4_fm24/fm24_rip_active_vs_idle.json'
    previous = PRIOR / 'verification.json'
    capture_hash = digest(capture)
    verify = json.loads(previous.read_text(encoding='utf-8-sig'))
    rows = verify['captures']['24']['phases']['active2']['rows']
    normal_hits = [item for item in rows if item['unwind'] == '0x52f7620' and item.get('boundary')]
    checks['archived_fm24_capture_sha256'] = capture_hash == '563443f27d2e7a5b6f269ad23b01ae72ca0c90091563497d08663065f70b38a0'
    checks['archived_fm24_normal_runtime_sites'] = {item['rva'] for item in normal_hits} == {'0x52f7655', '0x52f765d'}

    catalog_path = ROOT / 'legacy_mirror/fm27game/tracks/t28_qme_quick_match_engine_decomp/out/qme_engine_catalog.json'
    catalog = json.loads(catalog_path.read_text(encoding='utf-8-sig'))
    types = sorted({item['stat_type'] for item in catalog['qme_distribution']['distributions']})
    checks['catalog_stat_count'] = len(types) == 22 and 'fouls_made' in types
    sources = {path.relative_to(ROOT).as_posix(): digest(path) for path in (truth, previous, catalog_path)}
    sources[capture.relative_to(ROOT).as_posix()] = capture_hash
    return sources, {'level': L4, 'source': capture.relative_to(ROOT).as_posix(), 'rows': normal_hits,
                     'scope': '历史真机 RIP 落在 FM24 Normal 初始化函数内，缺少比赛模式及输入输出标签。'}, types


def audit_reference(checks):
    mt = MT19937(5489)
    mt_words = [mt.next_u32() for _ in range(10)]
    checks['mt_reference_seed_5489'] = mt_words == [3499211612, 581869302, 3890346734, 3586334585, 545404204, 4161255391, 3922919429, 949333985, 2715962298, 1323567403]
    checks['poisson_reference_boundary'] = [poisson_branch(rate) for rate in (0, math.nextafter(12.0, 0), 12, math.nextafter(12.0, math.inf))] == ['product', 'product', 'rejection', 'rejection']
    checks['attribute_signed_byte_mapping'] = all(normalized_attribute(raw) == sorted((1, 20, int((raw + 2) / 5)))[1] for raw in range(-128, 128))
    checks['sse_strength_boundary'] = all(strength_compare(left, right, factor) == expected for left, right, factor, expected in ((13, 10, 1.35, False), (14, 10, 1.35, True), (5, 4, 1.25, False), (6, 4, 1.25, True), (-2147483648, 2147483647, 1.35, False), (-2147483647, 2147483647, 1.35, True)))
    checks['rating_examples'] = all(rating_writeback(raw) == expected for raw, expected in ((6400, (6, 640)), (6545, (7, 655)), (9999, (10, 1000)), (12000, (10, 1000)), (-1, (1, 1)), (2147483647, (1, 1))))
    rating_cases = 0
    reference_ok = True
    for score, d4, n91, n92, n93, aa, ab in itertools.product((6400, 7040, 2147483647, -2147483648), (0, 1, 255), (0, 1, 4), (0, 1, 4), (0, 1), (0, 1, 2), (0, 2)):
        raw = (score - 600*d4 - 200*n91 + 550*n92 - 750*n93 - 60*int(aa == 1) - 900*ab) & 0xffffffff
        raw = struct.unpack('<i', struct.pack('<I', raw))[0]
        words = [struct.unpack('<i', struct.pack('<I', (raw + offset) & 0xffffffff))[0] for offset in (500, 5)]
        expected = raw, min(10, max(1, int(words[0]/1000))), min(1000, max(1, int(words[1]/10)))
        reference_ok &= fm27_rating_fixed_block(score, d4=d4, n91=n91, n92=n92, n93=n93, aa=aa, ab=ab) == expected
        rating_cases += 1
    checks['rating_independent_arithmetic'] = reference_ok
    moments = []
    draw_count = 16000
    for rate in (0, 0.5, 2, 11.999, 12, 35, 100):
        rng = random.Random(27024)
        draws = [poisson_reference(rate, rng) for _ in range(draw_count)]
        mean = statistics.mean(draws)
        variance = statistics.variance(draws)
        checks[f'poisson_reference_moments_{rate}'] = (all(value >= 0 for value in draws)
                                                     and abs(mean - rate) <= 6 * math.sqrt(rate / draw_count)
                                                     and abs(variance - rate) <= 6 * math.sqrt((rate + 2 * rate**2) / draw_count))
        moments.append({'rate': rate, 'draws': draw_count, 'mean': mean, 'variance': variance, 'seed': 27024})
    return {'reference_poisson': moments, 'synthetic_rating_cases': rating_cases, 'reference_mt_words': mt_words,
            'paired_native_fixtures': 0, 'new_live_fixtures': 0, 'mode_labeled_background_fixtures': 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='verify saved JSON without rewriting it')
    parser.add_argument('--require-exact', action='store_true', help='return exit status 2 while full engine closure is pending')
    args = parser.parse_args()
    if sys.version_info[:2] != (3, 14):
        parser.error('run with py -3.14')
    helpers = runpy.run_path(str(PRIOR / 'verify_w4_05.py'))
    checks = {}
    binary = {}
    evidence = {}
    for version in (24, 27):
        binary[str(version)], evidence[str(version)] = audit_binary(version, helpers, checks)
    checks['cross_generation_constant_encodings'] = all(
        (left['encoding'], left['value']) == (right['encoding'], right['value'])
        for left, right in zip(evidence['24']['factors'], evidence['27']['factors'], strict=True)
    )
    sources, live, stat_types = audit_prior(checks)
    samples = audit_reference(checks)
    samples['archived_fm24_normal_rips'] = len(live['rows'])
    report = OUT / 'REPORT.md'
    checks['report_exists_and_is_nonempty'] = report.is_file() and bool(report.read_text(encoding='utf-8-sig').strip())
    artifact_pass = all(checks.values())
    exact_closed = not BLOCKERS
    result = {
        'all_pass': artifact_pass and exact_closed,
        'artifact_verification_pass': artifact_pass,
        'exact_engine_closed': exact_closed,
        'samples': samples, 'checks': checks,
        'scope': {'binary_reads': [binary[key]['file'] for key in binary], 'levels': [L3, L4, PENDING],
                  'unresolved': BLOCKERS, 'scorer_and_assist_formula': None, 'native_team_rate_formula': None,
                  'home_advantage_delta': None, 'native_score_error': None},
        'binary': binary, 'evidence': evidence, 'archive_observation': live, 'fm27_catalog_stat_types': stat_types,
        'sources': sources, 'report_sha256': digest(report) if checks['report_exists_and_is_nonempty'] else None,
        'script_sha256': {path.name: digest(path) for path in (Path(__file__), OUT / 'reimpl_qme_engine.py')},
        'python': f'{sys.version_info.major}.{sys.version_info.minor}',
    }
    target = OUT / 'verification.json'
    if args.check:
        if result != json.loads(target.read_text(encoding='utf-8')):
            parser.exit(1, 'verification.json differs from the rebuilt evidence\n')
    else:
        tmp = target.with_suffix('.json.tmp')
        tmp.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        tmp.replace(target)
    print(json.dumps({key: result[key] for key in ('all_pass', 'artifact_verification_pass', 'exact_engine_closed')}))
    print(f'{sum(checks.values())}/{len(checks)} checks, {target.stat().st_size:,} bytes')
    if not artifact_pass:
        print('Failed checks:', ', '.join(name for name, passed in checks.items() if not passed))
        return 1
    return 2 if args.require_exact and not exact_closed else 0


if __name__ == '__main__':
    raise SystemExit(main())
