"""Compare bounded native football simulation ranges, using RVAs throughout."""
from bisect import bisect_right
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import struct

from capstone import Cs, CS_ARCH_X86, CS_MODE_64
from capstone.x86_const import X86_OP_IMM, X86_OP_MEM, X86_OP_REG, X86_REG_RIP

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = HERE / 'out'
DECODER = Cs(CS_ARCH_X86, CS_MODE_64)
DECODER.detail = True
LITE = Cs(CS_ARCH_X86, CS_MODE_64)
BASELINES = {
    24: ('bin/fm24/fm.exe', 491339776, 0x140000000, '.sdata', '.idata',
         'e1059eee82fa7832188831521a3fa633ec3260dd98d03da48b16661147e3ab48',
         'ca7df32e05961ab0c30bfba932502df196fa14c46639ce51683ea243dc837c03'),
    27: ('bin/game_plugin.dll', 406938072, 0x180000000, '.xtext', '.text',
         '4781439443abfb4b8197de03f1bed5b76063c862d014cfe01c5f54d83c9875ee',
         '0e3d62e40666a7a8900c17f701b646703734e8949e9edb24febb1333151b128b'),
}
ANCHORS = {
    'air_density': 0x47D376A, 'quadratic': 0x47473C4, 'pitch_area': 0x4885485,
    'goal_geometry': 0x48C0FC6, 'coordinate_noise': 0x477A8BE,
    'gk_attribute_gate': 0x1DAB001, 'gk_action_labels': 0x7DA3EB,
    'xg_key': 0x348B31, 'shot_result_label': 0x42FDCFA,
    'var_rules': 0x12FB760, 'rules_setup': 0x452C523, 'var_window': 0x47DB28C,
    'offside_reference': 0x47D8A89, 'offside_sort': 0x47DAA80,
    'penalty_area': 0x483E5F3, 'penalty_event': 0x5994E,
    'stoppage_minutes': 0x1A3A32, 'dead_ball_stats': 0x381B409,
    'tactics_apply': 0x42F638B, 'tactics_copy': 0x270BAA9,
    'tactics_overlap': 0x2707D80, 'tactics_producer': 0x2AF1ED1,
    'tactics_roles': 0x42F8B49, 'tactics_position': 0x42F50A9,
    'tactics_export': 0x380F2AF, 'tactics_factory': 0x42DFF70,
    'oi_marking': 0x488BB49, 'oi_weak_foot': 0x4970419,
}


def occurrences(data, pattern):
    offset = data.find(pattern)
    while offset >= 0:
        yield offset
        offset = data.find(pattern, offset + 1)


class Image:
    def __init__(self, version):
        name, total, base, code_name, data_name, expected_full, expected_code = BASELINES[version]
        path = ROOT / name
        self.sections = {}
        self.code_name, self.data_name = code_name, data_name
        with path.open('rb') as binary:
            header = binary.read(1024)
            pe, = struct.unpack_from('<I', header, 0x3C)
            assert header[pe:pe+4] == b'PE\0\0'
            optional = pe + 24
            self.base, = struct.unpack_from('<Q', header, optional + 24)
            assert self.base == base and path.stat().st_size == total
            directory, length = struct.unpack_from('<II', header, optional + 112 + 24)
            count, = struct.unpack_from('<H', header, pe + 6)
            first = optional + struct.unpack_from('<H', header, pe + 20)[0]
            binary.seek(first)
            headers = binary.read(40 * count)
            for start in range(0, len(headers), 40):
                section = headers[start:start+8].rstrip(b'\0').decode('ascii')
                if section not in (code_name, data_name, '.xcode'):
                    continue
                virtual, rva, raw, file_offset = struct.unpack_from('<4I', headers, start+8)
                size = min(virtual, raw)
                if section == '.xcode':
                    assert rva <= directory and directory + length <= rva + size and length % 12 == 0
                    binary.seek(file_offset + directory - rva)
                    table = binary.read(length)
                    assert len(table) == length
                    continue
                binary.seek(file_offset)
                data = binary.read(size)
                assert len(data) == size
                self.sections[section] = rva, data
        self.code_rva, self.code = self.sections[code_name]
        self.data_rva, self.data = self.sections[data_name]
        self.functions = {a: b for a, b, _ in struct.iter_unpack('<III', table)
                          if self.code_rva <= a < b <= self.code_rva + len(self.code)}
        self.starts = sorted(self.functions)
        code_hash = sha256(self.code).hexdigest()
        self.metadata = {
            'path': name, 'size': total, 'image_base': hex(base),
            'full_sha256_truth_table': expected_full, 'full_sha256_recomputed': None,
            'code_sha256': code_hash, 'code_sha256_expected': expected_code,
            'comparative_data_sha256': sha256(self.data).hexdigest(),
            'exception_directory_sha256': sha256(table).hexdigest(),
            'exception_directory': [hex(directory), length], 'functions': len(self.starts),
            'sections': {s: [hex(rva), len(data)] for s, (rva, data) in self.sections.items()},
        }
        assert code_hash == expected_code, self.metadata

    def read(self, rva, length):
        for start, data in self.sections.values():
            if start <= rva and rva + length <= start + len(data):
                return data[rva-start:rva-start+length]
        raise ValueError(f'outside allowlist: {rva:#x} + {length:#x}')

    def owner(self, rva):
        idx = bisect_right(self.starts, rva) - 1
        if idx >= 0 and rva < self.functions[self.starts[idx]]:
            return self.starts[idx]
        return None

    def instructions(self, start, end=None):
        end = self.functions[start] if end is None else end
        return list(DECODER.disasm(self.read(start, end-start), start))

    def find(self, pattern, sections=None):
        names = self.sections if sections is None else sections
        return [rva + offset for name in names for rva, data in [self.sections[name]]
                for offset in occurrences(data, pattern)]


def rip_target(instruction):
    return next((instruction.address + instruction.size + op.mem.disp for op in instruction.operands
                 if op.type == X86_OP_MEM and op.mem.base == X86_REG_RIP), None)


def record(image, instruction):
    item = {'rva': hex(instruction.address), 'bytes': instruction.bytes.hex(),
            'mnemonic': instruction.mnemonic, 'operands': instruction.op_str}
    target = rip_target(instruction)
    if target is not None:
        item['rip_target'] = hex(target)
        try:
            item['rip_first_4_bytes'] = image.read(target, 4).hex()
        except ValueError:
            pass
    return item


def instruction_pattern(instruction, flexible=False):
    data = instruction.bytes
    holes = set()
    if rip_target(instruction) is not None or flexible:
        holes.update(range(instruction.disp_offset, instruction.disp_offset + instruction.disp_size))
    if instruction.group(1) or instruction.group(2):  # jump or call
        holes.update(range(instruction.imm_offset, instruction.imm_offset + instruction.imm_size))
    return tuple(None if i in holes else byte for i, byte in enumerate(data))


def make_signatures(instructions, name, flexible):
    signatures = []
    # Overlapping windows with an exact four-byte seed and at least nine fixed bytes.
    for index in range(0, len(instructions)-4, 3):
        group = instructions[index:index+5]
        pattern = sum((instruction_pattern(i, flexible) for i in group), ())
        chunks = [(m.start(), m[0].encode('latin1')) for m in re.finditer('[^\\u0100]+', ''.join(
            '\u0100' if b is None else chr(b) for b in pattern))]
        shift, seed = max(chunks, key=lambda hit: len(hit[1]))
        if len(seed) >= 4 and sum(b is not None for b in pattern) >= 9:
            signatures.append((seed, shift, chunks, name, group[0].address))
    return signatures


def discover_by_code(fm24, fm27):
    sources = {}
    for topic, anchor in ANCHORS.items():
        start = fm27.owner(anchor)
        if start is None:
            continue
        ins = fm27.instructions(start)
        assert any(i.address == anchor for i in ins), (topic, hex(anchor))
        sources[topic] = (start, ins)
    seeds = defaultdict(list)
    for name, (start, ins) in sources.items():
        signatures = make_signatures(ins, name, True)
        anchor = ANCHORS[name]
        near = sorted(signatures, key=lambda row: abs(row[4] - anchor))[:24]
        spread = signatures[::max(1, math.ceil(len(signatures) / 24))]
        for seed, shift, chunks, topic, address in near + spread:
            seeds[seed].append((shift, chunks, topic, address))
    votes = defaultdict(lambda: defaultdict(set))
    for seed, signatures in seeds.items():
        for offset in occurrences(fm24.code, seed):
            for shift, chunks, topic, address in signatures:
                begin = offset - shift
                if begin < 0 or not all(fm24.code.startswith(chunk, begin + at) for at, chunk in chunks):
                    continue
                rva = begin + fm24.code_rva
                owner = fm24.owner(rva)
                if owner is not None:
                    votes[topic][owner].add((address, rva))
    result = {}
    for topic in ANCHORS:
        ordered = sorted(votes[topic].items(), key=lambda item: (-len({a for a, _ in item[1]}), item[0]))[:10]
        result[topic] = [{'fm24_owner': hex(owner), 'distinct_source_windows': len({a for a, _ in windows}),
                          'matches': [[hex(a), hex(b)] for a, b in sorted(windows)[:16]]}
                         for owner, windows in ordered]
    return result


def float_bytes(*values):
    return struct.pack('<' + 'f' * len(values), *values)


PATTERNS = {
    'air_triplet': float_bytes(273.15, 8.31446, 0.0289644),
    'quadratic_pair': float_bytes(1/24, -1/48),
    'pitch_block': float_bytes(25, 1.093, 16.459, 9.15, 35, 19, 50, 4.66, 4.5, -2.44, -16.459, 20.13, -20.13),
    'goal_width': float_bytes(7.32), 'half_goal_width': float_bytes(3.66),
    'molar_mass': float_bytes(0.0289644), 'gas_constant': float_bytes(8.31446),
    'tick_24': float_bytes(1/24), 'negative_48': float_bytes(-1/48),
    'var_token': b'var_rules\0', 'stoppage_token': b'injury_time\0',
    'gk_catch': b'GK_SAVE_CATCH\0', 'gk_parry': b'GK_SAVE_PARRY\0',
    'shot_result': b'was_shot_a_goal\0', 'xg_model_key': b'xg_model\0',
    'xg_feature_key': b'normalised_distance_to_goal\0', 'xg_intercept': b'intercept\0',
    'tactics_unpack': b'simatch::unpack_tactical_changes\0',
    'tactics_creator': b'TEAM_TACTIC_CREATOR_CHANGE@simatch',
    'tactics_oop': b'TACTICS_CREATOR_OOP_POSITION_CHANGE@simatch',
    'tactics_mapping': b'IP_TO_OOP_MAPPING_CHANGE@simatch',
    'tactics_pressing': b'oop_pressing_intensity\0',
    'tactics_mentality': b'mentality_id\0',
    'penalties_awarded': b'penalties_awarded\0',
}


def data_refs(image, targets):
    refs = defaultdict(list)
    # SSE scalar and LEA candidates. Require exact Capstone instruction boundaries
    # for matches before returning them. REX may precede or follow the SSE prefix.
    search = re.compile(rb'(?=(?:(?:[\xF2\xF3][\x40-\x4f]?\x0f[\x10\x11\x2e\x2f\x58\x59\x5c\x5e\x5d\x5f])|(?:[\x48\x4c]\x8d))[\x05\x0d\x15\x1d\x25\x2d\x35\x3d](.{4}))', re.S)
    by_owner = defaultdict(set)
    for m in search.finditer(image.code):
        offset = m.start()
        target = image.code_rva + m.end(1) + struct.unpack('<i', m[1])[0]
        if target in targets:
            rva = image.code_rva + offset
            owner = image.owner(rva)
            if owner is not None:
                by_owner[owner].add(rva)
    for owner, candidates in by_owner.items():
        for instruction in image.instructions(owner):
            if instruction.address in candidates and (target := rip_target(instruction)) in targets:
                refs[target].append((owner, instruction.address))
    return refs


def discover_constants(image):
    hits = {label: image.find(pattern) for label, pattern in PATTERNS.items()}
    targets = {rva + displacement for label, rvas in hits.items() for rva in rvas
               for displacement in ({'air_triplet': range(0, 12, 4), 'quadratic_pair': (0, 4),
                                     'pitch_block': (8, 36, 40)}.get(label, (0,)))}
    refs = data_refs(image, targets)
    return {label: [{'rva': hex(rva), 'bytes': PATTERNS[label].hex(),
                     'xref_count': sum(len(refs.get(rva + offset, ())) for offset in offsets),
                     'xrefs': [[hex(rva + offset), hex(owner), hex(addr)]
                               for offset in offsets for owner, addr in refs.get(rva + offset, ())][:300]}
                    for rva in rvas]
            for label, rvas in hits.items()
            for offsets in [({'air_triplet': range(0, 12, 4), 'quadratic_pair': (0, 4),
                              'pitch_block': (8, 36, 40)}.get(label, (0,)))]}


def save_json(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + '\n', encoding='utf-8')


def discover():
    OUT.mkdir(exist_ok=True)
    fm24, fm27 = Image(24), Image(27)
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--code-only', action='store_true')
    args = parser.parse_args()
    if not args.code_only:
        constants = {str(version): discover_constants(image) for version, image in [(24, fm24), (27, fm27)]}
        save_json(OUT / 'constant_candidates.json', constants)
        print('Constant and string scans saved.', flush=True)
    code = discover_by_code(fm24, fm27)
    save_json(OUT / 'code_candidates.json', code)
    for topic, candidates in code.items():
        print(topic, [(c['fm24_owner'], c['distinct_source_windows']) for c in candidates[:3]])


if __name__ == '__main__':
    discover()
