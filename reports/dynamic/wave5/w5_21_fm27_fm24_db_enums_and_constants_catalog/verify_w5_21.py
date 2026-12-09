"""Extract and verify the W5-21 business enum catalog using bounded PE reads."""

import hashlib
from pathlib import Path
import struct

from capstone import Cs, CS_ARCH_X86, CS_MODE_64
from capstone.x86_const import X86_OP_IMM, X86_OP_MEM, X86_REG_RIP

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
IMAGES = {
    'FM24': ('bin/fm24/fm.exe', '.sdata', ('.idata', '.xtls')),
    'FM27': ('bin/game_plugin.dll', '.xtext', ('.text', '.xdata', '.sdata')),
}
CS = Cs(CS_ARCH_X86, CS_MODE_64)
CS.detail = True


class Image:
    def __init__(self, version):
        self.version = version
        self.file, self.code, self.business_data = IMAGES[version]
        self.allowed = (self.code, *self.business_data)
        path = ROOT / self.file
        self.size = path.stat().st_size
        self.payloads = {}
        with path.open('rb', buffering=0) as stream:
            def read(offset, size):
                if not 0 <= offset <= offset + size <= self.size:
                    raise ValueError(f'{version}: invalid file range {offset:#x}+{size:#x}')
                stream.seek(offset)
                result = stream.read(size)
                if len(result) != size:
                    raise OSError(f'{version}: short read at {offset:#x}')
                return result

            dos = read(0, 64)
            pe = struct.unpack_from('<I', dos, 60)[0]
            if dos[:2] != b'MZ' or not 64 <= pe <= 4096:
                raise ValueError(f'{version}: invalid DOS header')
            coff = read(pe, 24)
            signature, machine, count, self.timestamp = struct.unpack_from('<4sHHI', coff)
            optional_size = struct.unpack_from('<H', coff, 20)[0]
            if signature != b'PE\0\0' or machine != 0x8664 or not 1 <= count <= 96 or not 64 <= optional_size <= 512:
                raise ValueError(f'{version}: invalid x64 PE header')
            optional = read(pe + 24, optional_size)
            if struct.unpack_from('<H', optional)[0] != 0x20B:
                raise ValueError(f'{version}: expected PE32+')
            self.base = struct.unpack_from('<Q', optional, 24)[0]
            headers_size = struct.unpack_from('<I', optional, 60)[0]
            directory = pe + 24 + optional_size
            self.header_end = directory + 40 * count
            if self.header_end > headers_size:
                raise ValueError(f'{version}: section table outside headers')
            self.sections = {raw.rstrip(b'\0').decode('ascii'): (rva, vsize, offset, size)
                             for raw, vsize, rva, size, offset in struct.iter_unpack('<8sIIII16x', read(directory, count * 40))}
            if len(self.sections) != count:
                raise ValueError(f'{version}: duplicate sections')
            self.excluded = {name: bounds for name, bounds in self.sections.items() if name not in self.allowed}
            if any(size and offset < self.header_end for _, _, offset, size in self.excluded.values()):
                raise ValueError(f'{version}: excluded section overlaps headers')
            self.arch_offset = self.sections['.arch'][2] if version == 'FM24' else None
            for name in self.allowed:
                _, _, start, size = self.sections[name]
                end = start + size
                if (not size or start < headers_size or (self.arch_offset is not None and end > self.arch_offset)
                        or any(other_size and start < other + other_size and other < end
                               for _, _, other, other_size in self.excluded.values())):
                    raise ValueError(f'{version}: unsafe read range for {name}')
                self.payloads[name] = read(start, size)

    def area(self, name):
        rva, vsize, _, size = self.sections[name]
        return rva, self.payloads[name], min(vsize, size)

    def at(self, rva, size):
        for name in self.allowed:
            start, vsize, offset, raw_size = self.sections[name]
            index = rva - start
            if 0 <= index <= index + size <= min(vsize, raw_size):
                return name, offset + index, self.payloads[name][index:index + size]
        raise ValueError(f'{self.version}: RVA {rva:#x}+{size:#x} outside allowlist')

    def evidence(self, rva, size):
        name, offset, data = self.at(rva, size)
        return {'rva': rva, 'section': name, 'file_offset': offset, 'bytes_hex': data.hex()}

    def instructions(self, rva, size):
        return CS.disasm(self.at(rva, size)[2], rva)

    def metadata(self):
        return {'file': self.file, 'file_size': self.size, 'image_base': self.base,
                'coff_timestamp': self.timestamp, 'header_read_through': self.header_end,
                'excluded_sections': list(self.excluded), 'arch_file_offset': self.arch_offset,
                'sections_read': [{'name': name, 'rva': self.sections[name][0], 'file_offset': self.sections[name][2],
                                   'bytes_read': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
                                  for name, data in self.payloads.items()]}



def analyze(image, inventory, level):
    labels = inventory(image)
    sites = {'FM24': (0x50B165A, 0x50B1666), 'FM27': (0x4186D51, 0x4186D5D)}
    flags = []
    for rva in sites[image.version]:
        compare = next(image.instructions(rva, 15))
        branch = next(image.instructions(rva + compare.size, 15))
        if compare.mnemonic != 'cmp' or branch.mnemonic != 'je' or compare.operands[1].type != X86_OP_IMM:
            raise ValueError(f'{image.version}: invalid display dispatch at {rva:#x}')
        load = next(image.instructions(branch.operands[0].imm, 15))
        ref = load.operands[1]
        if load.mnemonic != 'lea' or ref.type != X86_OP_MEM or ref.mem.base != X86_REG_RIP:
            raise ValueError(f'{image.version}: invalid display reference at {load.address:#x}')
        string_rva = load.address + load.size + ref.mem.disp
        raw, terminator, _ = image.at(string_rva, 80)[2].partition(b'\0')
        if not raw or not terminator:
            raise ValueError(f'{image.version}: invalid display string at {string_rva:#x}')
        flags.append({'id': compare.operands[1].imm, 'label': raw.decode('ascii'), 'level': level,
                      'instructions': [image.evidence(i.address, i.size) for i in (compare, branch, load)],
                      'string': image.evidence(string_rva, len(raw) + 1)})

    constants = {}
    if image.version == 'FM27':
        for name, rva, mnemonic in [('wage_cap', 0x24137C8, 'cmp'), ('condition_kind_mask', 0x24137EC, 'movabs'),
                                    ('condition_filter_upper_bound', 0x2413818, 'cmp')]:
            ins = next(image.instructions(rva, 15))
            if ins.mnemonic != mnemonic or ins.operands[1].type != X86_OP_IMM:
                raise ValueError(f'FM27: invalid contract instruction at {rva:#x}')
            constants[name] = {'value': ins.operands[1].imm, 'level': level, **image.evidence(rva, ins.size)}
        mask = constants['condition_kind_mask']
        mask['selected_kinds'] = [i for i in range(mask['value'].bit_length()) if mask['value'] & (1 << i)]
        for name, rva, size in [('kind_read', 0x2413804, 3), ('kind_write', 0x241388B, 3),
                                ('tag_write', 0x241388E, 4), ('bit_test', 0x241381D, 4)]:
            mask[name] = image.evidence(rva, size)
        for name, rva in [('renewal_multiplier', 0x4C5D400), ('wage_demand_step', 0x4DE7E48)]:
            raw = image.at(rva, 4)[2]
            constants[name] = {'value': struct.unpack('<f', raw)[0], 'f32_bits': int.from_bytes(raw, 'little'),
                               'level': level, **image.evidence(rva, 4)}
    return {'constants': constants, 'families': {
        key: {'label_evidence': rows, 'confirmed_id_to_label': flags if key == 'transfer_offer_display_flag' else [],
              'engine_id_domain_closed': False} for key, rows in labels.items()}}


def main():
    import argparse
    import json
    from tempfile import NamedTemporaryFile

    from extract_w5_21 import L3, L4, RULES, inventory, normalize

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build', action='store_true', help='regenerate catalog and report before verification')
    args = parser.parse_args()
    catalog_path = OUT / 'fm27_fm24_enums_catalog.json'
    report_path = OUT / 'REPORT.md'
    verification_path = OUT / 'verification.json'
    truth = (ROOT / 'docs/TRUTH_TABLE.md').read_bytes()
    catalog = {'task': 'W5-21', 'schema_version': 1, 'exact_engine_closed': False,
               'scope': {'truth_table': 'docs/TRUTH_TABLE.md', 'truth_table_sha256': hashlib.sha256(truth).hexdigest(),
                         'dynamic_capture_collected': False, 'comparison_unit': 'unique normalized literal or asset label'},
               'contract_layout': {'stride': 8, 'fields': {'amount': [0, 'u32'], 'cond': [4, 'u16'],
                                                           'kind': [6, 'u8'], 'tag': [7, 'u8']},
                                   'level': L4, 'source': 'docs/TRUTH_TABLE.md, W1-05'},
               'binary': {}, 'versions': {}, 'deltas': {}}
    for version in IMAGES:
        image = Image(version)
        catalog['binary'][version] = image.metadata()
        catalog['versions'][version] = analyze(image, inventory, L3)

    lines = ['# W5-21 FM27 与 FM24 业务枚举和常量目录', '',
             f'{L3} 两版业务区段的字符串、资源路径、原始字节和经反汇编确认的数值见 JSON。', '',
             f'{L4} W1-05 真机证据确认合同条款每项 8 字节，字段为 `u32 amount@+0`、`u16 cond@+4`、`u8 kind@+6`、`u8 tag@+7`。本次从磁盘复核 FM27 的 kind 和 tag 指令。 [真值表](../../docs/TRUTH_TABLE.md) [W1-05](../../wave1/w1_05_contract_agent_closure/REPORT.md)', '',
             f'{L3} 下表按归一化名称统计扫描命中的字面量和资源后缀。完整业务枚举仍待复核，JSON 将其增删数量记为 `null`。', '',
             '| 类别 | FM24 命中 | FM27 命中 | 共有 | FM27 独有 | FM24 独有 |', '|---|---:|---:|---:|---:|---:|']
    for key, (title, _) in RULES.items():
        before, after = ({normalize(row['label']) for row in catalog['versions'][version]['families'][key]['label_evidence']}
                         for version in ('FM24', 'FM27'))
        catalog['deltas'][key] = {'FM24_observed': len(before), 'FM27_observed': len(after), 'shared': len(before & after),
                                 'FM27_only_count': len(after - before), 'FM24_only_count': len(before - after),
                                 'FM27_only_labels': sorted(after - before), 'FM24_only_labels': sorted(before - after),
                                 'engine_FM27_added': None, 'engine_FM27_removed': None}
        lines.append(f'| {title} | {len(before)} | {len(after)} | {len(before & after)} | {len(after - before)} | {len(before - after)} |')
    lines.extend(['', '## 整数和常量', '',
                  f'{L3} 两版报价显示分支均将 `0x80` 映射到 `agent fee`，将 `0x100` 映射到 `min fee release clause`。这两个值属于报价显示字段。 [W4-06](../../wave4/w4_06_fm24_transfer_contract_scouting_training_vs_fm27/REPORT.md)', '',
                  f'{L3} FM27 合同更新点的工资上限为 500,000,000，condition 筛选掩码为 `0x3002778EF38`，该路径的掩码测试上界为 41。JSON 收录置位 kind、续约乘数和工资诉求步进。条款 kind 的名称仍待确认。', '',
                  f'{L3} FM24 仅读取 PE 头和 `.sdata`、`.idata`、`.xtls`。业务区段均在 `.arch` 起点之前。FM27 读取 PE 头和 `.xtext`、`.text`、`.xdata`、`.sdata`。验证记录每个已读区段的 SHA-256。', '',
                  '## 复现', '', '```powershell', 'py -3.14 -B verify_w5_21.py --build', 'py -3.14 -B verify_w5_21.py', '```', '',
                  '`artifact_verification_pass` 表示落盘产物通过重扫验证。`all_pass` 同时要求 `exact_engine_closed`。', ''])
    report = '\n'.join(lines)

    def save(path, contents):
        with NamedTemporaryFile(dir=OUT, prefix=path.name + '.', suffix='.tmp', delete=False,
                                mode='w', encoding='utf-8', newline='\n') as stream:
            temporary = Path(stream.name)
            stream.write(contents)
        try:
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)

    def encode(value):
        return json.dumps(value, ensure_ascii=False, indent=2) + '\n'

    if args.build:
        save(catalog_path, encode(catalog))
        save(report_path, report)
    checks = []

    def check(name, expected, actual):
        checks.append({'name': name, 'expected': expected, 'actual': actual, 'pass': expected == actual})

    check('catalog_replays', True, json.loads(catalog_path.read_text(encoding='utf-8')) == catalog)
    check('report_replays', True, report_path.read_text(encoding='utf-8') == report)
    check('truth_table_u8_kind', True, b'u8 kind@+6' in truth)
    fm24 = catalog['binary']['FM24']
    check('fm24_allowlist', ['.sdata', '.idata', '.xtls'], [row['name'] for row in fm24['sections_read']])
    check('fm24_arch_payload_excluded', True, '.arch' in fm24['excluded_sections'] and all(
        row['file_offset'] + row['bytes_read'] <= fm24['arch_file_offset'] for row in fm24['sections_read']))
    samples = {}
    for version, edition in catalog['versions'].items():
        flags = edition['families']['transfer_offer_display_flag']['confirmed_id_to_label']
        check(f'{version}_display_flags', [[128, 'agent fee'], [256, 'min fee release clause']],
              [[row['id'], row['label'].casefold()] for row in flags])
        samples[version] = {'label_records_by_family': {key: len(group['label_evidence']) for key, group in edition['families'].items()},
                            'confirmed_id_to_label_rows': len(flags), 'constants': len(edition['constants'])}
    constants = catalog['versions']['FM27']['constants']
    check('fm27_contract_constants', [500_000_000, 0x3002778EF38, 41, 0x3F8CCCCD, 0x3D23D70A],
          [constants[key][field] for key, field in [('wage_cap', 'value'), ('condition_kind_mask', 'value'),
           ('condition_filter_upper_bound', 'value'), ('renewal_multiplier', 'f32_bits'), ('wage_demand_step', 'f32_bits')]])
    mask = constants['condition_kind_mask']
    check('fm27_contract_u8_kind_tag', ['385806', '885a06', 'c6420700'],
          [mask[key]['bytes_hex'] for key in ('kind_read', 'kind_write', 'tag_write')])
    passed = all(row['pass'] for row in checks)
    closed = catalog['exact_engine_closed']
    result = {'all_pass': passed and closed, 'artifact_verification_pass': passed, 'exact_engine_closed': closed,
              'samples': samples, 'checks': checks, 'scope': catalog['scope'], 'binary': catalog['binary']}
    save(verification_path, encode(result))
    if json.loads(verification_path.read_text(encoding='utf-8')) != result:
        raise ValueError('Verification JSON failed round trip')
    print(json.dumps({'artifact_verification_pass': passed, 'exact_engine_closed': closed, 'checks': len(checks),
                      'failed': [row['name'] for row in checks if not row['pass']]}))
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
