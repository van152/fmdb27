"""Reviewed static interpretations for W6-05 (editor.exe)."""
from __future__ import annotations

import re

import capstone

import fm27_config as cfg
import w6_04_rules_aom_closure as prev
import w6_05_ida as ida


def check(condition, message):
    prev.check(condition, message)


class Static(prev.Static):
    """Use the private IDB export or the read-only W6-04 export, with explicit provenance."""

    def local(self, fn):
        return all((ida.IDA / f'{fn}.{ext}').is_file() for ext in ('c', 'asm'))

    def origin(self, fn):
        if all((prev.ida.OUT / f'{fn}.{ext}').is_file() for ext in ('c','asm')):
            return prev.ida.OUT
        return ida.IDA

    def decomp(self, fn):
        fn = fn.removeprefix('0x')
        if fn not in self._text:
            self._text[fn] = (self.origin(fn) / f'{fn}.c').read_text(encoding='utf-8')
        return self._text[fn]

    def assembly(self, fn):
        fn = fn.removeprefix('0x')
        if fn not in self._instructions:
            lines = (self.origin(fn) / f'{fn}.asm').read_text(encoding='utf-8').splitlines()
            self._instructions[fn] = dict(line.split('  ', 1) for line in lines)
        return self._instructions[fn]

    def decode_at(self, va, count=1):
        md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        return [dict(va=hex(addr), bytes=self.data(hex(addr), size).hex(), instruction=f'{m} {ops}'.strip())
                for addr, size, m, ops in md.disasm_lite(self.data(hex(va), 15 * count), va, count)]

    def site(self, fn, va, excerpt=None):
        fn, va = fn.removeprefix('0x'), va.removeprefix('0x')
        row = super().site(fn, va, excerpt)
        raw = self.decode_at(int(va, 16))
        check(bool(raw), f'cannot decode PE instruction at {va}')
        op = row['instruction'].split()[0].lower().removeprefix('retn') or 'ret'
        check(raw[0]['instruction'].split()[0] == op or (op, raw[0]['instruction'].split()[0]) in {
            ('jnb', 'jae'), ('jz', 'je'), ('jnz', 'jne'), ('cmovnz', 'cmovne'), ('cmovnb', 'cmovae'),
            ('sal', 'shl'), ('repe', 'repz'), ('shl', 'sal'), ('cmovz', 'cmove'), ('rep', 'rep'),
        }, f'IDA/PE opcode mismatch at {va}: {row["instruction"]} / {raw[0]["instruction"]}')
        row['instruction_bytes'] = raw[0]['bytes']
        prefix = '' if self.origin(fn) == ida.IDA else '../../w6_04_rules_aom/out/'
        row['artifacts'] = [prefix + f for f in row['artifacts']]
        return row

    def auto(self, fn, mnemonic_or_operand, excerpt):
        va = next((v for v, line in self.assembly(fn).items() if mnemonic_or_operand in line), None)
        check(va is not None, f'no {mnemonic_or_operand} in {fn}')
        return self.site(fn, va, excerpt)

    def vslot(self, table, offset):
        if not hasattr(self, '_tables'):
            self._tables = ida.js(ida.IDA / 'tables.json')
        t = self._tables[table]
        row = next(r for r in t['slots'] if r['offset'] == offset)
        va = int(t['va'], 16) + offset
        check(row['slot_va'] == hex(va) and row['is_function'] and
              int.from_bytes(self.data(hex(va), 8), 'little') == int(row['target_va'], 16), f'bad slot {table}+{offset}')
        return dict(table_name=table, table_va=t['va'], **row)


# Additional constructors outside the main 1,397-entry registration routine.
ALT_REG = {
    'StSi': ('1401bc430', '1401bcda5', '1401bcdae', 'set_on_all_sub_items', '对所有子项设置'),
    'Opts': ('1400abde0', '1400ada5f', '1400ada68', 'options', '选项'),
    'reas': ('1400abde0', '1400adcdd', '1400adce6', 'reason', '原因'),
    'shrd': ('1400abde0', '1400ae07d', '1400ae086', 'shared', '共享'),
    'cont': ('1400abde0', '1400ac56a', '1400ac573', 'contents', '内容'),
    'valu': ('1400abde0', '1400ae53f', '1400ae548', 'value', '值'),
    'vers': ('1400abde0', '1400ae596', '1400ae59f', 'version', '版本值'),
}

# These are descriptions of evidenced uses, not invented expansions of abbreviations.
EXTRA_RULES = {
    'CCin': ('Start-date sort byte', '开始日期排序字节', 'partial', '读取缺省值 0xff；非缺省值写入日期对象 +40；该值按有符号字节参与排序。官方全名及枚举域未证实。', [
        ('140e2b890', '140e2d3c0', 'if ( (_BYTE)v214 == 0xFF )'),
        ('140e2b890', '140e2d5b6', '*((_BYTE *)v187 + 40) = v428;'),
        ('140e2b890', '140e2d6c5', 'if ( v245 >= *(char *)(v247 + 40) )')]),
    'cont': ('Continent database reference', '大洲数据库引用', 'static_use_verified',
             '数据库引用分派 case 5；W2-03 将表 5 识别为 continents。通用文本注册中的同码名称 contents 不用于断言此规则的领域含义。', [
        ('140600cf0', '140600d2b', 'result = 1668247156;')]),
    'regi': ('Region database reference', '地区数据库引用', 'static_use_verified', '数据库引用分派 case 19；与另一码 Regi 区分。', [
        ('140600cf0', '140600d25', 'result = 1919248233;')]),
    'dbnm': ('Database name field', '数据库名称字段', 'partial', '通用字段分派；输出只承诺静态名称路径，不承诺每一处选择器的意义。', [
        ('1405ff1f0', '1405ff2d1', '1684172397')]),
    'DPcd': ('Date input to competition rule date calculation', '赛事规则日期计算输入', 'partial', '读取嵌套日期字段；缺省分支与日历输入已见，正式名称未证实。', [
        ('1411557b0', '141155840', 'while ( *(_DWORD *)v5 != 1146119012 )')]),
    'MRfd': ('Fixture-date input to rule calculation', '规则计算的比赛日期输入', 'partial', '按字段码取输入，再做日历/年份调整；MR 的正式含义未证实。', [
        ('141155900', '141155930', None)]),
    'NRfd': ('Fixture-date input to rule calculation', '规则计算的比赛日期输入', 'partial', '按字段码取输入，再做日历/年份调整；NR 的正式含义未证实。', [
        ('141158460', '141158490', None)]),
    'CHst': ('unknown', '未知', 'unknown', '在字段容器构造中写入 4CC；尚未绑定到该档的业务含义。', [
        ('1407f8380', '1407fe1d7', 'DWORD2(v1064) = 1128821620;')]),
}

for code, va, off, num, role, zh, status in (
    ('Clat', '140eec4d7', 72, 1131176308, 'City latitude', '城市纬度', 'static_use_verified'),
    ('Clon', '140eec434', 76, 1131179886, 'City longitude', '城市经度', 'static_use_verified'),
    ('Calt', '140eec58b', 80, 1130458228, 'City signed-word field', '城市记录的有符号双字节字段', 'partial'),
    ('Catt', '140eec593', 84, 1130460276, 'City signed-byte field', '城市记录的有符号字节字段', 'partial'),
    ('Cinh', '140eec4cb', 82, 1130983016, 'City signed-byte field', '城市记录的有符号字节字段', 'partial'),
):
    EXTRA_RULES[code] = (role, zh, status, f'城市字段 getter 分派读取对象 +{off}；对照 FM24 城市表；不外推同码异义或字段值域。', [
        ('140eec400', va, f'== {num} )'),
    ])

# No application or input data is opened by this analysis module.
FIX_VTABLES = [f'??_7{x}@sicomps@@6B@' for x in ('FIXTURE', 'FIXTURE_RESULT')]
AOM_DISTRIBUTIONS = {1: '0x141b775c8', **{k: f'??_7DISTRIBUTION_{n}@sidistribution@@6B@'
                    for k, n in ((2, 'STEAMWORKS'), (3, 'EPIC'), (11, 'PLAYFAB'))}}
AOM_ACCOUNTS = {k: f'??_7USER_ACCOUNT_{n}@sidistribution@@6B@'
                for k, n in ((1, 'NONE'), (2, 'STEAMWORKS'), (3, 'EPIC'), (11, 'PLAYFAB'))}

# Explicit reviewed evidence list; --build can regenerate these from a clean task directory.
VA_TARGETS = '''1400abde0 1401bc430 1405ff1f0 140eec400 1411557b0 141155900 141158460 1407f8380
1402295e0 140229d00 14022ab20 14022cd80 14022a410 14035c230 140357e00 14035a2e0 14035bf00
1403f3130 1403fb910 140406130 140489f10 1405f57c0 1403f0c50 1403f01f0 1403f31d0 1403fd160 140406490 140356100
1410bf060'''.split()


def aom_static(s):
    site = s.site
    # The writer performs a lookup, not a hardcoded 256-way switch.
    writer = [site('140257b30', '140257d10', 'sub_140355DB0(a2 + 56, &v12)'),
              site('140355db0', '140355e82', 'v11 = sub_140229D00(v9, *v7);'),
              site('140229d00', '140229d00', 'return *(_QWORD *)(v4 + 40);'),
              site('140355db0', '140355e92', '*(_QWORD *)v11 + 240LL'),
              site('140355db0', '140355ea2', '*(_QWORD *)v12 + 64LL'),
              site('140355db0', '140355eb0', 'v13 = *((_QWORD *)v7 + 1);'),
              site('140355db0', '140355ecb', '(*a2, &v16, 8)')]
    check(set(re.findall(r'\*\(_BYTE \*\)\(v\d+ \+ 32\) = (\d+);', s.decomp('1402295e0'))) == {'1', '2', '3', '11'},
          'distribution registration key set changed')
    registrations = {
        1: ('None', '140229930', 'v38', '1402298b3', 'sub_14035C230(v31, v4);', '14035c230', '14035c2c1',
            'USER_ACCOUNT_NONE', 'default 分支创建的无平台账号处理器；未见 kind 1 的非空 payload 生产点，不能断言恒为零。'),
        2: ('Steamworks', '140229aa2', 'v44', '140229671', 'sub_140357E00(v8, v4);', '1403f3130', '1403f31a9',
            'USER_ACCOUNT_STEAMWORKS', 'Steam 用户的 64 位 ID；登录从 SteamUser 接口取值，空接口时传 0。不是 Steam Workshop 文件 ID。'),
        3: ('Epic', '1402299f2', 'v41', '1402296ba', 'sub_14035A2E0(v14, v4);', '1403fb910', '1403fb98d',
            'USER_ACCOUNT_EPIC', 'EOS Product User ID 转为字符串后的 64 位哈希；并非 EOS 句柄指针。'),
        11: ('PlayFab', '1402297e2', 'v28', '140229703', 'sub_14035BF00(v20, v4);', '140406130', '1404061b6',
             'USER_ACCOUNT_PLAYFAB', '登录响应的 Entity.Id 字符串的 64 位哈希；不是 Token 或另一个 PlayFab 字段。'),
    }
    rows = []
    for k, (name, reg_va, var, ctor_va, ctor_expr, acct, acct_va, klass, payload) in registrations.items():
        dispatch = s.vslot(AOM_DISTRIBUTIONS[k], 240)
        export = s.vslot(AOM_ACCOUNTS[k], 64)
        reverse = s.vslot(AOM_ACCOUNTS[k], 72)
        check(export['target_va'] == '0x14035c5b0' and reverse['target_va'] == '0x14035c5c0', 'account converter changed')
        fn = dispatch['target_va'][2:]
        getter = site(fn, fn, 'return *(_QWORD *)(a1 + 112);')
        more = []
        if k == 2:
            more.extend([site('1403f31d0', '1403f337d', 'v14 = v25[0];'),
                         site('1403f31d0', '1403f338f', 'sub_140355960(v11, v12, v14);')])
        elif k == 3:
            more.extend([site('1403fd160', '1403fd186', 'v3 = sub_140489F10(a2);'),
                         site('140489f10', '140489f3a', 'EOS_ProductUserId_ToString'),
                         site('1403fd160', '1403fd1b0', 'sub_140355960(v5, v6, *(_QWORD *)(*(_QWORD *)(a1 + 72) + 32LL));')])
        elif k == 11:
            more.extend([s.auto('140406490', '; "Id"', 'v18 = sub_1410CB9A0("Id");'),
                         site('140406490', '1404069f4', 'v45 = sub_1405F57C0(v70);'),
                         site('140406490', '140406a01', 'sub_140355960(v44, v46, v45);')])
        if k in {3, 11}:
            more.extend([site('1405f57c0', '1405f57f6', 'return sub_1403F0C50(v3, v2);'),
                         site('1403f0c50', '1403f0c57', 'return sub_1403F01F0('),
                         site('1403f01f0', '1403f0280', 'v28 = 0xB492B66FBE98F273uLL * *a1;')])
        rows.append(dict(kind=k, handler=name, status='partial' if k == 1 else 'static_use_verified',
                         payload=payload, condition={1:'default config branch; map key is 1, not input kind',
                         2:'selected platform 2', 3:'selected platform 3', 11:'if config supplies 11'}[k],
                         slots=[dispatch, export, reverse], evidence=[
                         site('1402295e0', reg_va, f'*(_BYTE *)({var} + 32) = {k};'),
                         site('1402295e0', ctor_va, ctor_expr), site(acct, acct_va, klass + '::`vftable\''), getter,
                         site('14035c5b0', '14035c5b0', 'return a2;'),
                         site('14035c5c0', '14035c5c0', 'return a2;'), *more]))
    # Legacy cases and conversions are separate from the set of actual registrations.
    rows.extend([
        dict(kind=0, status='partial', handler=None, payload='v3 单个 qword 的内存标签；不是 v4 handler 注册的证据。',
             evidence=[site('140258af0', '140258db4', 'sub_140355960')]),
        dict(kind=4, status='partial', handler=None, payload='迁移函数尝试查找 kind 4；只有查到 handler 才把 kind 5 经 vslot +72 转为 kind 4。尚未发现该版注册/ID 域。',
             evidence=[site('140356100', '140356175', 'v9 = sub_140229D00('),
                       site('140356100', '140356198', '*(_QWORD *)v10 + 72LL'),
                       site('140356100', '1403561a4', 'sub_140355960(a1, v12, v11);')]),
        dict(kind=5, status='partial', handler=None, payload='迁移 5→4 的旧值；无 kind 4 handler 时不执行这条转换。字段具体平台未证实。',
             evidence=[site('140356100', '14035615f', 'if ( v3 != v5 && *(_BYTE *)v5 <= 5u )')]),
        dict(kind=9, status='partial', handler=None, payload='迁移调用将 kind 11 的 qword 原样转存到 9 并移除 11；不是 kind 9 自身注册的证据。',
             evidence=[site('140356100', '140356291', 'sub_140355960(a1, v5, *(_QWORD *)(result + 8));')]),
    ])
    # Follow the deterministic first reader edge using PE bytes, not editor execution.
    esc = s.assembly('14234710c')
    check('7E0F0DDFh' in esc['0x142347154'] and '16h' in esc['0x14234715f'] and 'jns' in esc['0x142347163']
          and '144772080h' in esc['0x142a9876f'] and '20AA01Bh' in esc['0x142a9877a'], 'reader trampoline changed')
    first_target = 0x144772080 - 0x20aa01b
    next_block = s.decode_at(first_target, 10)
    check(next_block[6]['instruction'].startswith('cmova') and next_block[9]['instruction'] == 'ret', 'reader transfer changed')
    # Statically evaluate constant transfers and stop at the next VM block, without process execution.
    mask = 0xffffffff
    edx0 = 0x055855ef
    check(((edx0 >> 19) & 1) == 1 and '55855EFh' in esc['0x14234714d'], 'unexpected SHLD carry input')
    check(s.decode_at(0x14234713e)[0]['bytes'] == '4c219209f05d3c', 'reader scratch mask changed')
    # Saved r10 AND its complement is zero; XOR restores odd parity in the low byte at 0x14234718b.
    r10d = 0x9c4f47c7 ^ edx0
    edx = ((edx0 << 13) | (r10d >> 19)) & mask
    tail0 = s.decode_at(0x1426c808e, 14)
    check([r['bytes'] for r in tail0[2:]] == ['41b918651769','41c1fa1f','4181e92ae7ff78','41c1c11f',
          '0f84197ed4ff','be19ded83e','410fa4f110','41c1e111','488d350f000000','4c8d0d8de24800','4c0f46ce','41ffe1'], 'reader second block changed')
    r9d = (0x69176518 - 0x78ffe72a) & mask
    check(r9d != 0, 'JE reader edge changed')
    r9d = (r9d >> 1) | ((r9d & 1) << 31)
    r9d = ((r9d << 16) | (0x3ed8de19 >> 16)) & mask
    check(((r9d >> 15) & 1) == 0 and ((r9d << 17) & mask) != 0, 'CMOVBE reader edge changed')
    block2 = 0x1426c80c8 + 0x48e28d
    tail1 = s.decode_at(block2, 6)
    check(tail1[-1]['va'] == '0x142b56370' and tail1[-1]['instruction'] == 'ret', 'third reader block changed')
    back = 0x142b56364 + 0x53cf77d - 0x5bde95f
    check(back == 0x142347182 and ((edx ^ 0x97ad9486)&255).bit_count() % 2 == 1
          and 'cmovnp' in esc['0x1423471a8'], 'reader parity edge changed')
    ptr = int.from_bytes(s.data('1422a0308', 8),'little')
    block3 = ptr - 0x265081b - 0x5552289
    tail2 = s.decode_at(block3, 17)
    check(tail2[-1]['va'] == '0x142871c12' and tail2[-1]['instruction'] == 'ret', 'reader continuation changed')
    block4 = 0x142871bf6 - 0x2781423 - 0x1006dcd3 + 0x32fbbaa9 - 0x207bd650
    tail3 = s.decode_at(block4, 22)
    check(tail3[-1]['va'] == '0x142880fc2' and tail3[-1]['instruction'] == 'jmp r14'
          and (0x47cc9ea7 - (0x208190b4+0x33aa7d27)) & mask, 'reader next edge changed')
    # RCL preserves the nonzero SUB's ZF=0, so CMOVE does not replace R14.
    block5 = 0x142880fad + 0x2041ed1 - 0x1f25620
    tail4 = s.decode_at(block5, 17)
    check(tail4[-1]['va'] == '0x14299d89b' and tail4[-1]['instruction'] == 'ret', 'reader return edge changed')
    epilogue = 0x14299d880 + 0x11cce2d + 0xb65f63 - 0x5df007b1 + 0x5bb7735c
    stop = s.decode_at(epilogue, 2)
    check(epilogue == 0x1423471bb and stop[-1]['instruction'] == 'ret', 'reader stack transfer changed')
    return dict(writer_evidence=writer, manager_evidence=[
        s.auto('14022ab20', 'DISTRIBUTION_MANAGER', 'DISTRIBUTION_MANAGER::`vftable\''),
        site('14022a410', '14022a410', 'return a1 + 32;'),
        site('140217900', '140217b18', 'sub_14022A410(qword_142035F08)'),
        s.auto('14022cd80', '+70h]', '*(_QWORD *)(a1 + 112) = a4;'),
    ],
        reader=dict(evidence=[site('140258af0', '140258dc7', 'sub_140355F10'),
                              site('140355f10', '140355f10'), site('14231c960', '14231c960'),
                              site('14234710c', '142347163'), site('14234710c', '142a9877a'),
                              site('14234710c', '14234713e'), site('14234710c', '1423471a8'),
                              site('14234710c', '1423471b3')],
                    old_stop_va='0x1423471b3', first_trampoline_target=hex(first_target),
                    path=[hex(va) for va in (first_target,0x1426c808e,block2,back,block3,block4,block5,epilogue)],
                    blocks=[next_block,tail0,tail1,tail2,tail3,tail4,stop], image_pointer=dict(va='0x1422a0308', value=hex(ptr)),
                    candidate_next_va=hex(0x142880f6c + 0x3417bd7 - 0x5df062aa + 0x5a63d33a),
                    stop_va=stop[-1]['va'],
                    reasoning='SHR r9d by 22 forces JNS to 0x142a98761. Its RET target is 0x144772080−0x20aa01b. At 0x1426c807e SHLD sets CF=1, so CMOVA is not taken. Later JZ and CMOVBE are not taken (nonzero SUB and SHL with CF=0). The RET from 0x142b56370 returns to 0x142347182. Since the low byte of EDX after XOR is 0xa4 (odd parity), CMOVNP selects the PE qword-derived target; next RET enters 0x142880f59. CMOVE keeps R14 (SUB gave ZF=0 and RCL preserves ZF). The block at 0x14299d85e returns to the stack exchange at 0x1423471bb. The R8-derived continuation is recorded as a candidate; the actual parser has not been located; do not infer the read-side converter from writer slots.'),
        branches=sorted(rows, key=lambda x: x['kind']), writer_constructed_keys=[1,2,3,11],
        other_u8_values=dict(status='unknown', known_writer_behavior='若查表无对象，原样写 u64；不意味着读端接受任意 kind。',
                            values=[k for k in range(256) if k not in {0,1,2,3,4,5,9,11}], stop_va='0x140355eb0'))


def fixture_static(s):
    site = s.site
    return [dict(name='context_override', offset=19, wire_type='i8', status='partial',
                 confirmed='0xff/-1 用调用者补值；0x140a3f410 取所选 stage 配置 +479，取不到时回退 0。其他输入原样写入 FIXTURE / FIXTURE_RESULT +63。通用初始化路径也从配置 +479 复制到该槽；完整业务枚举未证实。',
                 stop_va='0x140bb0ce1',
                 evidence=[site('140a3fca0', '140a3fd21', 'if ( v14 == -1 )'),
                           site('140a3fca0', '140a3fd27', 'if ( v14 == -1 )'),
                           site('140a3f1b0', '140a3f410', '(*(_QWORD *)v24 + 1000LL))(v24) + 479)'),
                           site('140a3f1b0', '140a3f41a', 'v25 = 0;'),
                           site('140a3f1b0', '140a3f979', 'LOBYTE(v70) = v25;'),
                           site('140a3fca0', '140a40bb5', 'sub_140BB1400('),
                           site('140bb1400', '140bb1798', '*(_BYTE *)(v25 + 63) = a10;'),
                           site('140bb0220', '140bb0ce1', '*(_BYTE *)(v83 + 63) = a12;'),
                           site('140b2d440', '140b2d5e1', '*(_BYTE *)(a2 + 63) = *(_BYTE *)(*(_QWORD *)(a1 + 240) + 479LL);')]),
            dict(name='fixture_flag_byte', offset=20, wire_type='u8', status='static_use_verified',
                 confirmed='非零门控后 DL 仍携带完整字节，经两类对象的 vslot +0xc8 写入 +0x3d，并将缓存优先级 +0x55 置 0xff。优先级计算直接将此字节加到基础优先级并写回缓存：这是优先级加值，不是逐位判定。',
                 limitation='0 不触发覆盖，保留由通用初始化从配置 +324 设置的加值；非零字节参与 8 位加法。不扩展为所有 0..255 均为有效业务值。其他生成路径不一定应用该字段。',
                 stop_va='0x140bb0d0c',
                 slots=[s.vslot(t, 200) for t in FIX_VTABLES],
                 evidence=[site('140a3fca0', '140a413ca', '*((_BYTE *)a2 + 22));'),
                           site('140a3fca0', '140a41425', 'sub_140BB0220('),
                           site('140b2d440', '140b2d5c3', '*(unsigned __int8 *)(v16 + 324)'),
                           site('140bb0220', '140bb0cec', 'if ( a13 != 0 )'),
                           site('140bb0220', '140bb0cf6', '*(_QWORD *)v83 + 200LL'),
                           site('1410c24c0', '1410c24c0', '*(_BYTE *)(a1 + 61) = a2;'),
                           site('1410c24c0', '1410c24c3', '*(_BYTE *)(a1 + 85) = -1;'),
                           site('1410bf060', '1410bf45b', '*a2 = *(_BYTE *)(a1 + 61) + v16;'),
                           site('140bb0220', '140bb0d0c', '*(_BYTE *)(v83 + 85) = v110;')]),
            dict(name='sequence_byte', offset=21, wire_type='u8', status='partial',
                 confirmed='三条 fixture 生成路径把完整字节存入 +0x3b。vslot +0xc0 在当前 +0x3a 为 0xff、指定赛事/阶段检查通过时用 +0x3b 填入 +0x3a；返回该字节。仅证实缓存槽的 0xff 缺省，不把输入 0xff 强行定义为无序号或推断完整枚举。',
                 stop_va='0x1410c819b',
                 gated_competition_ids=[102430, 2000179924, 2000317037],
                 slots=[s.vslot(t, 192) for t in FIX_VTABLES],
                 evidence=[site('140bb0220', '140bb0cce', '*(_BYTE *)(v83 + 59) = v111;'),
                           site('140bb1400', '140bb178d', '*(_BYTE *)(v25 + 59) = a2;'),
                           site('140a3fca0', '140a40102', 'sub_140BB18E0('),
                           site('140bb18e0', '140bb1ac9', '*(_BYTE *)(v20 + 59) = a2;'),
                           site('1410c8190', '1410c8195', 'if ( *(_BYTE *)(a1 + 58) == 0xFF )'),
                           site('1410c8190', '1410c81ba', 'if ( v4 == 102430 || v4 == 2000317037 || v4 == 2000179924 )'),
                           site('1410c8190', '1410c81f3', 'v7 = sub_140958490(v5, *(unsigned __int8 *)(a1 + 56), -1, 0, 1);'),
                           site('1410c8190', '1410c8217', '*(_BYTE *)(v6 + 58) = *(_BYTE *)(v6 + 59);'),
                           site('1410c8190', '1410c819b', 'return *(unsigned __int8 *)(a1 + 58);')])]
