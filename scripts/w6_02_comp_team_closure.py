#!/usr/bin/env python3
"""Build or reproduce the W6-02 COMP/TEAM L3 delta from existing IDA exports and v4000 members."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from functools import lru_cache
import hashlib
import json
import sys

import capstone
import pefile

import fm27_config as cfg
import w2_01_fm27_reader as wire
import w3_03_named_export as columns
import w6_02_comp_team_static as st

S, C, T = st.S, st.C, st.T
W5 = cfg.SCRATCH_DIR / 'w5_01_league6_wire'
BASE = W5 / 'out' / 'league6_wire_schema.json'
IDA, OUT = st.WORK / 'ida', st.WORK / 'out'
DELTA, REPORT, DONE = 'comp_team_l3_delta.json', 'REPORT.md', 'DONE.md'
EXPECTED = {S: (188, 69, 0, 119), C: (63, 29, 0, 34), T: (91, 26, 9, 56)}
COMP = {11: 'Premier League', 67: 'La Liga', 130931: 'CSL'}
TEAM = {602: 'Arsenal', 680: 'Manchester United', 110: 'China PR'}
SHOW = {S: COMP, C: COMP, T: TEAM, 'server/3': TEAM.keys() - {110},
        'server/9': {110}, 'server/10': {110}}
REFS = {'server/3', 'server/9', 'server/10'}
WAGE = '0/34/0/1/*/2/*/'
WAGE_SELECTORS = ('0/34/0/1/*/1', WAGE + '1')
FLAG_CASES = ('0/27',)
CONTROL_TYPES = {'v': 'vector count', 'if': 'branch selector', 'tag': 'tag', 'switch': 'selector'}
ASM_ALIASES = {'jz': 'je', 'jnz': 'jne', 'jnb': 'jae', 'setnz': 'setne', 'setz': 'sete',
               'cmovz': 'cmove', 'cmovnb': 'cmovae'}


class Invalid(ValueError):
    pass


def require(ok, message):
    if not ok:
        raise Invalid(message)


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def dump(doc):
    return json.dumps(doc, ensure_ascii=True, indent=2) + '\n'


def save(path, text):
    temp = path.with_suffix(path.suffix + '.tmp')
    temp.write_text(text, encoding='utf-8', newline='\n')
    temp.replace(path)


class Static:
    def __init__(self, baseline):
        self.pe = pefile.PE(str(cfg.EDITOR_EXE), fast_load=True)
        self.base = self.pe.OPTIONAL_HEADER.ImageBase
        require(self.base == 0x140000000 and digest(self.pe.__data__) == baseline['editor_sha256'],
                'editor.exe differs from the W5-01B fingerprint')
        self.cs = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        self.cs.detail = True
        self.asm = {}
        exports = sorted(IDA.glob('*.json'))
        if not exports:
            raise FileNotFoundError(IDA)
        self.export_count = len(exports)
        for export in exports:
            fn = int(export.name.split('.')[0], 16)
            for va, asm in load(export)['asm'].items():
                self.asm.setdefault(int(va, 16), (fn, export, asm))
        self.xml = load(cfg.FM27_SCHEMA_INDEX)['fields']

    @lru_cache(maxsize=None)
    def insn(self, va):
        require(va in self.asm, f'{va:#x}: missing instruction in existing exports')
        fn, export, ida_asm = self.asm[va]
        ins = next(self.cs.disasm(self.pe.get_data(va - self.base, 15), va, 1), None)
        mnem = ida_asm.partition(' ')[0]
        require(ins is not None and ASM_ALIASES.get(mnem, mnem) == ins.mnemonic,
                f'{va:#x}: existing IDA export disagrees with PE instruction: {ida_asm}')
        return ins, dict(va=hex(va), function_va=hex(fn), bytes=ins.bytes.hex(),
                         asm=f'{ins.mnemonic} {ins.op_str}'.rstrip(),
                         source=export.relative_to(cfg.ROOT).as_posix())

    def site(self, va):
        return self.insn(va)[1]

    def sites(self, vas):
        return [self.site(v) for v in dict.fromkeys(vas)]

    def call(self, va, target=None):
        ins, cite = self.insn(va)
        require(ins.mnemonic == 'call', f'{va:#x}: expected call')
        if target is not None:
            require(ins.operands[0].type == capstone.CS_OP_IMM and ins.operands[0].imm == target,
                    f'{va:#x}: call target changed')
        return {**cite, 'return_va': hex(va + ins.size)}

    def archive_call(self, ret):
        matches = [va for va in range(ret - 15, ret)
                   if va in self.asm and self.asm[va][2].split()[0:1] == ['call']
                   and self.insn(va)[0].size + va == ret]
        require(len(matches) == 1, f'{ret:#x}: expected one reader call ending at return')
        return self.call(matches[0])

    def imm(self, va, value):
        ins, cite = self.insn(va)
        require(any(op.type == capstone.CS_OP_IMM and op.imm == value for op in ins.operands),
                f'{va:#x}: expected immediate {value:#x}')
        return cite

    def code(self, va, fourcc):
        return self.imm(va, int.from_bytes(fourcc.encode('ascii'), 'big'))

    def mem(self, va, disp, size):
        ins, cite = self.insn(va)
        require(any(op.type == capstone.CS_OP_MEM and op.mem.disp == disp and op.size == size
                    for op in ins.operands), f'{va:#x}: expected {size}-byte operand at {disp:#x}')
        return cite

    def rip_ref(self, va):
        ins, _ = self.insn(va)
        operand = ins.operands[1]
        require(operand.type == capstone.CS_OP_MEM and operand.mem.base == capstone.x86.X86_REG_RIP,
                f'{va:#x}: expected RIP-relative memory reference')
        return va + ins.size + operand.mem.disp

    def hke_negative(self):
        sd, sm, sl, sj, gd, gm, gl, gj, sw, gr = st.HKE_NEG
        base, allowed = int.from_bytes(b'HKEd', 'big'), 'HKEd HKEm HKEs HKEt HKEv'.split()
        for va in (sd, gd):
            ins, _ = self.insn(va)
            require(ins.mnemonic == 'lea' and ins.operands[1].mem.disp == -base, 'HKE dispatch base changed')
        mask = sum(1 << (int.from_bytes(c.encode('ascii'), 'big') - base) for c in allowed)
        for va in (sm, gm):
            self.imm(va, mask)
        for va in (0x14080bd66, 0x1407f8d5b):
            self.imm(va, 0x12)
        for va in (sl, gl):
            self.mem(va, 0xd8, 8)
        for va, target in ((sj, 0x1407ed1d0), (gj, 0x1407ecd50)):
            require(self.insn(va)[0].mnemonic == 'jmp', 'HKE delegated property dispatch changed')
            self.imm(va, target)
        self.call(0x1407ef216, 0x1407ecc10)
        self.mem(0x1407ef201, 0xd8, 8)
        self.mem(sw, 0x16, 1)
        self.mem(gr, 0x16, 1)
        jump_targets = []
        for lea, entry, target in ((0x1407ed1eb, 0x1407ed1f6, 0x1407ed206), (0x1407ecd6a, 0x1407ecd77, gr)):
            code_base = int.from_bytes(b'VARd', 'big')
            varf = int.from_bytes(b'VARf', 'big')
            ins, _ = self.insn(lea)
            require(ins.operands[1].mem.disp == -code_base, 'VAR subhandler dispatch base changed')
            jpt = self.rip_ref(entry)
            disp = int.from_bytes(self.pe.get_data(jpt + (varf - code_base)*4 - self.base, 4), 'little', signed=True)
            require(jpt + disp == target, 'VARf jump-table target changed')
            jump_targets.append(dict(table_va=hex(jpt), case_va=hex(target), fourcc='VARf'))
        return dict(reachable_fourcc=allowed, dispatch_mask=hex(mask),
                    excluded_fourcc='VARf', excluded_case_proof=jump_targets,
                    evidence=self.sites((*st.HKE_NEG, 0x1407ef201, 0x1407ef216, 0x1407ed1f6, 0x1407ecd77)),
                    reason='Both COMP HKE dispatch masks admit only these five codes. The common subhandlers touch record+0x16 only for VARf; that case is not routed with COMP+0xd8. HKEt is handled separately at +0x14. No editor 4CC for HKE+0x16 is established or exported.')


def key_order(path):
    return tuple(-1 if p == '*' else int(p) for p in path.split('/'))


def table_counts(table):
    counts = Counter(c['status'] for c in table['columns'].values())
    return (sum(counts.values()), counts['named'], counts['internal_persisted'], counts['held'])


def l2(baseline):
    """Independently reparse real payloads; never use W5 replay samples as L2 values."""
    results, selected, payload_proofs = {}, {}, {}
    for arch in ('server', 'client'):
        arc = wire.FM27Archive(arch)
        for table in SHOW:
            side, text_tid = table.split('/')
            if side != arch:
                continue
            tid = int(text_tid)
            source = baseline['tables'][table]
            raw, grammar = arc.payload(tid), columns.grammar(side, tid)
            sha = digest(raw)
            require(sha == source['payload_sha256'], f'{table}: payload fingerprint changed')
            samples, rows_seen, routes = defaultdict(list), Counter(), defaultdict(Counter)
            count, wage_examples, wanted = 0, {}, SHOW[table]
            targets = {p for p, c in source['columns'].items() if c['status'] == 'held'}
            state, found = {}, {}
            for row in wire._walk(arc, tid, raw, state, False, True):
                count += 1
                uid, flag = row['uid'], row['flag']
                if table in REFS and uid not in wanted:
                    continue
                cells, per_row, tracked = {}, Counter(), set()
                pos = row['offset'] + 1
                for path, occurrence, off, size, value in columns.read_columns(grammar[flag], flag, raw, row):
                    require(off == pos, f'{table} row {row["ordinal"]}: noncontiguous column')
                    pos += size
                    datum = dict(uid=uid, row_ordinal=row['ordinal'], path=occurrence,
                                 member_offset=off, width=size, raw_value=value)
                    if uid in wanted or path in WAGE_SELECTORS or (table == S and path in (WAGE+'4', WAGE+'5')):
                        cells[occurrence] = datum
                    if path in targets:
                        tracked.add(path)
                        if per_row[path] < 2 and (uid in wanted or not samples[path]):
                            samples[path].append(datum)
                            per_row[path] += 1
                    if path in ('10/22', '11/43', '0/39', '0/38/0/5'):
                        routes[path][value] += 1
                    if table == S and path in (WAGE+'4', WAGE+'5'):
                        parts = occurrence.split('/')
                        group = '/'.join(parts[:5] + ['1'])
                        role = '/'.join(parts[:-1] + ['1'])
                        selector = (cells[group]['raw_value'], cells[role]['raw_value'], parts[-1])
                        wage_examples.setdefault(selector, datum)
                require(pos == row['end_offset'] - 12, f'{table} row {row["ordinal"]}: column/body diff')
                rows_seen.update(tracked)
                if uid in wanted:
                    require(uid not in found, f'{table}: duplicate showcase UID {uid}')
                    found[uid] = dict(ordinal=row['ordinal'], flag=flag, cells=cells)
            require(set(found) == set(wanted), f'{table}: missing showcase rows')
            require(state.get('footer_closed') and count == source['rows'], f'{table}: footer/row count mismatch')
            payload_proofs[table] = dict(payload_sha256=sha, rows=count, footer_closed=True)
            results[table] = dict(rows_seen=rows_seen, samples=samples, route_counts=routes, wages=wage_examples)
            selected[table] = found
    return results, selected, payload_proofs


def showcase(selected, results):
    def datum(table, uid, path):
        return selected[table][uid]['cells'][path]

    def value(table, uid, path):
        return datum(table, uid, path)['raw_value']

    comps, teams = [], []
    for uid, name in COMP.items():
        pairs = [('0/14', '0/45'), ('0/41', '0/46'), ('0/42', '0/47')]
        checks = []
        for a, b in pairs:
            require(value(S, uid, a) == value(C, uid, b), f'COMP UID {uid}: server/client disagree at {a}/{b}')
            checks.append(dict(server=datum(S, uid, a), client=datum(C, uid, b)))
        require(selected[S][uid]['ordinal'] == selected[C][uid]['ordinal'], f'COMP UID {uid}: ordinal mismatch')
        comps.append(dict(uid=uid, name=name, server_client=checks, alternatives_count=value(S, uid, '0/39'),
                          var_presence=value(S, uid, '0/37'), hke_presence=value(S, uid, '0/38')))
    route = results[T]['route_counts']
    require(route['10/22'] == {0: 100428} and route['11/43'] == {1: 502}, 'TEAM +0x2f route domain changed')
    for uid, name in TEAM.items():
        flag = selected[T][uid]['flag']
        nation = uid == 110
        require(flag == (11 if nation else 10), f'TEAM {uid}: unexpected class flag')
        rp, op, lp, dp, rep = ('11/43', '11/48', '11/22', '11/25', '11/23') if nation else (
            '10/22', '10/27', '10/1', '10/4', '10/2')
        owner = 'server/9' if nation else 'server/3'
        raw_owner = value(T, uid, op)
        require(raw_owner == selected[owner][uid]['ordinal'] and value(T, uid, rp) == int(nation),
                f'TEAM {uid}: owner/route mismatch')
        last_div = value(T, uid, dp)
        if nation:
            require(value(owner, uid, '0/61') == selected['server/10'][uid]['ordinal'] and last_div == 0xffffffff,
                    'China PR NTC/nation join or last division sentinel mismatch')
        else:
            require(value(owner, uid, '0/6') == name and last_div == selected[S][11]['ordinal'], f'{name}: club or COMP join failed')
        last_pos = st.signed(value(T, uid, lp), 1)
        require(last_pos == {602: 1, 680: 3, 110: 0}[uid], f'{name}: last position sample changed')
        teams.append(dict(uid=uid, name=name, flag=flag, route=datum(T, uid, rp),
                          owner=datum(T, uid, op), owner_table=owner, owner_uid=uid,
                          nation_ordinal=value(owner, uid, '0/61') if nation else None,
                          last_division=datum(T, uid, dp), last_division_uid=None if nation else 11,
                          last_position=last_pos, reputation_reference=value(T, uid, rep)))
    alt = [results[S]['samples'][p][0] for p in ('0/39/*/0', '0/39/*/1', '0/39/*/2')]
    require(len({(s['uid'], s['path'].rsplit('/',1)[0]) for s in alt}) == 1 and
            alt[0]['member_offset'] + 1 == alt[1]['member_offset'] and
            alt[1]['member_offset'] + 2 == alt[2]['member_offset'] and
            [s['raw_value'] for s in alt] == [2, 1991, 2013], 'AdLe non-empty record witness changed')
    return dict(competitions=comps, teams=teams, alternative_level_witness=alt,
                team_discriminator_counts={p: dict(hist) for p, hist in route.items()},
                alternative_level_count_histogram=dict(sorted(results[S]['route_counts']['0/39'].items())),
                hke_extra_byte_histogram=dict(results[S]['route_counts']['0/38/0/5']))


def joins(proof):
    out = {}
    for paths, ret, storage, code, en, zh, typ, bind, endpoint, extra, reason in st.NAMED:
        call = proof.archive_call(ret)
        case = proof.code(bind, code)
        name_code = st.ALIASES.get(code, code)
        if name_code in proof.xml:
            label = proof.xml[name_code].get('name')
            require(label in (None, '', en), f'{code}: scoped XML label differs: {label!r}')
        else:
            label = None
        if code == 'ccrt':
            string_rva = proof.rip_ref(0x14080c5b1) - proof.base
            require(proof.pe.get_data(string_rva, 17) == b'crowd_tendencies\x00', 'crowd_tendencies label changed')
            proof.mem(endpoint, 0x160, 2)
            proof.mem(0x1407f9dbe, 0x160, 2)
            proof.imm(0x1407ee722, 2)
            extra = (0x1407ee718, 0x1407ee722, *extra)
        if code in st.GETTERS:
            is_route = code == 'Tisn'
            proof.mem(endpoint, 0x2f if is_route else 0x30, 1 if is_route else 8)
            proof.mem(0x140be832e if is_route else 0x140be83e1, 0x2f if is_route else 0x30, 1 if is_route else 8)
            proof.call(0x140be854b, 0x1407783a0)
            proof.call(0x140be8525, 0x140778980)
            if is_route:
                proof.imm(0x140be9633, 1)
                proof.call(0x140f9d9dc, 0x140778980)
                extra = (*extra, 0x140f9d9ab, 0x140f9d9dc, 0x140f9da0e)
        if code in ('Tldi', 'Tlps', 'Tlpn', 'Tlpo'):
            off, width = {'Tldi': (0x60, 8), 'Tlps': (0xab, 1), 'Tlpn': (0xac, 1), 'Tlpo': (0xb2, 1)}[code]
            proof.mem(endpoint, off, width)
            proof.code(extra[-3], name_code)
            proof.code(extra[-2], code)
        if code in ('AdLe', 'aLdL', 'dLsY', 'dLeY'):
            proof.call(0x1407ef68a, 0x140813040)
            proof.call(0x14080fc13, 0x141197170)
            proof.mem(0x1407ef680, 0x108, 8)
            proof.mem(0x14080fbb5, 0x108, 8)
            if code != 'AdLe':
                disp, width = {'aLdL': (4, 1), 'dLsY': (0, 2), 'dLeY': (2, 2)}[code]
                proof.mem(endpoint, disp, width)
            extra = (0x1407ef680, 0x14080fbb5, *extra)
        for table, path in paths:
            require((table, path) not in out, f'duplicate audited join {table}/{path}')
            out[table, path] = dict(status='named', fourcc=code, english_name=en, chinese_name=zh,
                                    value_type=typ, storage=storage, handler_va=case['function_va'],
                                    binding_va=case['va'], handler_access='getter_only' if code in st.GETTERS else 'setter_confirmed',
                                    evidence=dict(reason=reason, read=call, binding=case, endpoint=proof.site(endpoint),
                                                  chain=proof.sites(extra), label_code=name_code if label else None))
    return out


def projections(proof, table, path, values, results):
    if table == S and path in FLAG_CASES:
        return [dict(fourcc=code, english_name=en, chinese_name=zh, storage='COMP+0x1a9', value_type='bool',
                     mask=mask, sample_values=[{**s, 'projected_value': bool(s['raw_value'] & mask)} for s in values],
                     evidence=[proof.code(bind, code), proof.imm(end, mask), proof.mem(0x14080e468, 0x1a9, 1)])
                for code, en, zh, mask, bind, end in st.FLAGS]
    if table == S and path in (WAGE + '4', WAGE + '5'):
        is_min = path.endswith('/4')
        end = 0x14080df5d if is_min else 0x14080df82
        label, zh = ('Min Wage', '最低工资') if is_min else ('Max Wage', '最高工资')
        finder = 0x14080cf1e
        proof.call(finder, 0x1410e1fd0)
        return [dict(fourcc=code, english_name=label, chinese_name=zh,
                     value_type='i32', selectors=dict(zip(WAGE_SELECTORS, (group, role))),
                     storage=f'COMP+0xc0 → TEAM_STAFFING_POLICY(+0x18={group}) → STAFFING_POLICY(+0x8={role})+{4 if is_min else 0}',
                     sample_values=[{**s, 'value': st.signed(s['raw_value'], 4)}] if s else [],
                     evidence=[proof.code(min_va if is_min else max_va, code), proof.imm(sel_va, role),
                               proof.site({1:0x14080ced9, 2:0x14080cf03, 3:0x14080cf19}[group]),
                               proof.site(finder), proof.mem(0x14080d043, 8, 1), proof.mem(end, 4 if is_min else 0, 4)])
                for group, role, prefix, min_va, max_va, sel_va in st.WAGES
                for code in [prefix + ('i' if is_min else 'x')]
                for s in [results[S]['wages'].get((group, role, path[-1]))]]
    return []


def scoped_blocker(table, path, ret):
    """Storage/blocked route annotations; no 4CC inferred from offset or range."""
    if table in (S, C):
        group = next((p for p in sorted(st.COMP_SUB, key=len, reverse=True)
                      if table == S and (path == p or path.startswith(p+'/'))), None)
        if group:
            return st.COMP_SUB[group]
        if table == C and path == '0/56':
            return st.COMP_SUB['0/51']
        if (table == S and path.startswith('0/9/0/12')) or (table == C and ret in (0x1407ee371, 0x1407ee3d0)):
            return ('COMP+0x191 selector array (the version byte is stack-only)',
                    '1-byte reader loop branches by wire version (12/14/15 entries); current data takes the 15-entry branch. No per-index editor dispatch was established.',
                    (0x1407ee371, 0x1407ee3cd, 0x1407ee3e9))
        if table == S and path.startswith('0/9/1/'):
            return ('COMP strings at +0x48/+0x40', 'The tag==4 branch is not exercised by any v4000 server row; scoped setter is unproven.', (0x1407ee4f7,0x1407ee511))
        if ret == 0x1410d6203:
            return ('stack-only byte in COMP+0x130 colour reader',
                    'Read into a temporary with no subsequent use. Not an object field.', (0x1407ee278,0x1407ee282,0x1410d6200))
        if ret == 0x1410d62f5:
            return ('COMP+0x13c → unpacked 3×5-bit colour channels with 0xff alpha',
                    'Unpacking and exact destination are proved, but this palette slot has no verified editor binding.',
                    (0x1407ee282,0x1410d62f2,0x1410d630c,0x1410d6317,0x1410d631d,0x1410d6320))
        if ret == 0x1410d633b:
            return ('COMP+0x140 → unpacked 3×5-bit colour channels with 0xff alpha',
                    'Unpacking and exact destination are proved, but this palette slot has no verified editor binding.',
                    (0x1407ee282,0x1410d6338,0x1410d634e,0x1410d6359,0x1410d635f,0x1410d6362))
        if ret == 0x1410d637f:
            return ('COMP+0x144', 'Single byte from the palette subreader; no named same-storage handler.', (0x1407ee282,0x1410d6369,0x1410d637c))
        if ret == 0x1410d36b3:
            return ('stack-only version in COMP+0x1a0 subreader',
                    'Version selects the seven-current-byte or six-legacy-byte read path; it is not an editor property.',
                    (0x1407ee34d,0x1410d36b0,0x1410d36da))
    if table == T:
        if path == '11/48':
            return ('TEAM_BASE+0x30 when +0x2f=1 → NATIONAL_TEAM_CONTAINER',
                    'NTC pointer fixup and ordinal join are proved, but no direct writable owner 4CC. Cclu is gated to the CLUB arm.',
                    (0x140be83e1, 0x140f9d9ab, 0x140f9d9dc, 0x140f9da1b, 0x140be8df2, 0x140be8c37, 0x140be8c3e))
        if path.startswith(('10/11','11/32')):
            return ('TEAM+0x38 → vector of people references',
                    'Read ordinal vector and fixup through people store; getter use does not establish an editor setter for this collection.',
                    (0x140a99c19,0x140a9a2f2,0x140a9a371,0x140aabb1d))
        if path.startswith('11/20'):
            return ('NATIONAL_TEAM+0xf0 → vector with 1/4/4/1 wire fields',
                    'Reader inserts the record through the helper; archive count is always zero. No scoped formation/4CC association.',
                    (0x140f9d8d8,0x140fa44f0))
        if ret == 0x140a99b44:
            return ('TEAM+0x80 → person reference', 'People fixup and interface adjustment established; business role and same-storage setter are not proved.',
                    (0x140a9a201,0x140a9a217,0x140a9a221))
        if ret == 0x140a99b78:
            return ('TEAM+0x98 → competition reference', 'Uses COMP fixup, but no named same-storage handler was established.', (0x140a9a228,0x140a9a243))
    return (None, None, ())


def entry(proof, table, path, col, named, results, negative):
    observed = {int(p['caller'],16) for e in col['evidence'] for p in e['parts']}
    offset = {p['mem_off'] for e in col['evidence'] for p in e['parts'] if p.get('mem_off')}
    values = results[table]['samples'][path]
    width, kind = col['width'], col['wire_kind']
    typ = ('string' if kind == 'string' else 'unknown' if kind == 'held' else
           f'{"i" if col["signed_control"] else "u"}{width*8} {CONTROL_TYPES[kind]}' if kind in CONTROL_TYPES
           else f'{"u"+str(width*8) if width in (1,2,4,8) else "bytes["+str(width)+"]"} raw')
    rec = dict(table=table, path=path, status='held', fourcc=None, english_name=None, chinese_name=None,
               value_type=typ, reader_va=None, handler_va=None, storage=None, wire_kind=kind,
               width=width, row_class=col['row_class'], reader_slot_va=col['reader_slot_va'],
               evidence={}, sample_values=values, observed_rows=results[table]['rows_seen'][path])
    reads = [proof.archive_call(r) for r in sorted(observed)]
    if not reads:
        exact = st.EXTRA_CALLS.get((table,path))
        if table == S and path.startswith(('0/9/0/12/0/', '0/9/0/12/1/')):
            exact = st.LEGACY_SELECTOR_CALL
        if exact:
            reads = [proof.call(exact)]
    if reads:
        rec['reader_va'] = reads[0]['va'] if len(reads) == 1 else None
    rec['evidence']['reads'] = reads
    rec['evidence']['read_basis'] = 'W5 replay caller' if observed else 'static only' if reads else 'not established'
    if (table, path) in named:
        spec = named[table,path]
        require(observed == {int(spec['evidence']['read']['return_va'],16)} and rec['observed_rows'] > 0,
                f'{table}/{path}: audited join disagrees with archive read path')
        rec.update(spec)
        code = spec['fourcc']
        rec['sample_values'] = [{**s, 'decoded_value': decoded} for s in values for decoded in [
            (s['raw_value'] == 1) if code == 'Tisn' else st.signed(s['raw_value'], 1)
            if code in ('Tlps','Tlpn','Tlpo') else s['raw_value']]]
        return rec
    if (table,path) == (S,'0/38/0/5'):
        require(observed == {0x1407ecd35} and col['evidence'][0]['parts'][0]['allocation']['inner'] == 0x16,
                'HKE persisted byte moved')
        rec.update(status='internal_persisted_field', storage='COMP+0xd8 → HKE+0x16')
        rec['evidence']['negative_handler_scan'] = negative
        return rec
    ret = next(iter(observed)) if len(observed) == 1 else None
    storage, reason, cites = scoped_blocker(table, path, ret)
    if ret in st.CODE_ONLY:
        code, proven_storage, route, note = st.CODE_ONLY[ret]
        if code == 'IsHu':
            rec['evidence']['partial_getter'] = dict(fourcc=code, mask=1, storage=proven_storage, chain=proof.sites(route))
        else:
            rec['evidence']['private_4cc'] = dict(fourcc=code, storage=proven_storage, chain=proof.sites(route))
        storage, reason, cites = proven_storage, note, route
    ps = projections(proof, table, path, values, results)
    if ps:
        rec['evidence']['conditional_projections'] = ps
        reason = ('Only scoped bit masks are bound; the complete byte is not a single 4CC.' if path in FLAG_CASES
                  else 'The generic vector leaf covers multiple selectors. Exact min/max properties only apply to the explicitly verified selector pairs.')
    rec['evidence']['reason'] = reason or col['held_reason']
    rec['evidence']['blocking_vas'] = list(dict.fromkeys([*(hex(v) for v in cites),
        *(a['va'] for a in reads), *col['blocking_vas']]))
    rec['evidence']['scoped_trace'] = proof.sites(cites)
    rec['storage'] = storage or (f'{col["row_class"]} fixed-this +{next(iter(offset))}' if len(offset) == 1 else None)
    return rec


def build():
    baseline = load(BASE)
    require((baseline['binary'], baseline['db_version'], baseline['L4']) == ('editor.exe', 4000, 0), 'unexpected W5 baseline')
    require({t:table_counts(baseline['tables'][t]) for t in EXPECTED} == EXPECTED, 'W5-01B coverage changed')
    proof = Static(baseline)
    results, selected, payload_proofs = l2(baseline)
    sample = showcase(selected, results)
    named = joins(proof)
    negative = proof.hke_negative()
    fields, coverage = [], {}
    for table, (total, n0, i0, h0) in EXPECTED.items():
        source = baseline['tables'][table]['columns']
        delta = [entry(proof, table, path, c, named, results, negative)
                 for path in sorted(source, key=key_order) if (c := source[path])['status'] == 'held']
        cnt = Counter(r['status'] for r in delta)
        require(len(delta) == h0 and cnt.total() == h0, f'{table}: held path set incomplete')
        require({p for t,p in named if t == table} == {r['path'] for r in delta if r['status'] == 'named'},
                f'{table}: named spec not applied exactly')
        coverage[table] = dict(total=total, before=dict(named=n0, internal=i0, held=h0),
                               after=dict(named=n0+cnt['named'], internal=i0+cnt['internal_persisted_field'], held=cnt['held']))
        fields.extend(delta)
    require(sum(c['after']['held'] for c in coverage.values()) + len(named) + 1 == len(fields), 'delta accounting mismatch')
    return dict(schema='w6_02_comp_team_l3_delta_v1', binary='editor.exe', editor_sha256=baseline['editor_sha256'],
                db_version=4000, evidence_level='L3', L4=0, reader_va_convention='exact call instruction; evidence also gives return VA',
                baseline=BASE.relative_to(cfg.ROOT).as_posix(), baseline_sha256=digest(BASE.read_bytes()),
                reused_ida_exports=proof.export_count, payload_proofs=payload_proofs, coverage=coverage,
                sample_checks=sample, fields=fields)


def report(doc):
    out = ['# W6-02 — COMP / TEAM L3 静态闭合', '',
           '复用既有 IDA 语料，全部地址均属 `editor.exe`。L2 重新读取真实 v4000 档案；L4 = 0。', '',
           '| 表 | 总路径 | 具名前 → 后 | 内部前 → 后 | Held 前 → 后 |', '|---|---:|---:|---:|---:|']
    for table, c in doc['coverage'].items():
        before, after = c['before'], c['after']
        out.append(f'| `{table}` | {c["total"]} | {before["named"]} → {after["named"]} | '
                   f'{before["internal"]} → {after["internal"]} | {before["held"]} → {after["held"]} |')
    out += ['', '## 关键 L3 证据', '',
            '- **COMP 备选联赛级别**：`0x1407ef236` 读 `AdLe` 计数；`0x1407ef68a` 写入 `COMP+0x108` 的 6 字节元素向量。`0x14080c1b3` / `0x14080fc13` 将编辑操作路由至 `0x141197170`；级别写元素 `+4`（输入减一），起止年写 `+0/+2`。',
            '- **COMP 观众倾向**：server/client 共用 `0x1407ee72b`，`ccrt` 在 `0x14080c58d` 解码，`0x14080c5b1` 引用 `crowd_tendencies`，`0x14080c5e2` 写同一 WORD。',
            '- **COMP HKE 内部字节**：`0x1407ef216` 传递 `COMP+0xd8`；`0x1407ecd32` 读子记录 `+0x16`。getter/setter 入口的 `0x58201` 掩码只允许 `HKEd/m/s/t/v`。共同子 handler 读写 `+0x16` 的唯一 case 是 `VARf`，不进入 HKE 路由。',
            '- **TEAM**：四个上季字段由 CLUB 别名显式委派至 TEAM setter；JSON 分别保存别名比较、传入 TEAM 4CC 和实际写指令。`+0x2f` 控制 `+0x30` fixup：`0x140be854b`（CLUB）或 `0x140be8525`（NTC）。`Tisn` 为 `==1` 的 getter；`Cclu` 仅是 CLUB 分支 getter，不是球队归属 setter；NTC 分支仍 held。',
            '- **条件绑定**：`COMP+0x1a9` 的 3 个已证 bit 属性与工资叶子的 8 对 selector/4CC 只写入 `conditional_projections`，不把整个字节或通用向量列误计为具名。',
            '- **高价值但未闭合**：`COMP_HISTORY` inline loader `0x1410d6410` 不等于在全局记录中按 COMP 筛选的 `chst`；扣分 loader `0x1410e3aa0` 当前无非空记录。TEAM 阵型／国字号附加记录、奖金／注册／转播等未建立的业务映射保留 held，不借用相邻偏移或其他 XML 字段的名称。', '',
            '## L2：真实档案交叉核验', '',
            '三张目标表和三个参照表的载荷 SHA-256 均与 W5-01B 一致；所有成员的行边界和 footer 闭合，三张目标表的列跨度逐行验证。', '',
            '| 赛事 | UID | server/client `ccrt` | 同值的两个未定语义镜像列 | `AdLe` 数量 | VAR/HKE 存在位 |',
            '|---|---:|---:|---|---:|---|']
    for c in doc['sample_checks']['competitions']:
        vals = [x['server']['raw_value'] for x in c['server_client']]
        out.append(f'| {c["name"]} | {c["uid"]} | {vals[0]} | {vals[1]} / {vals[2]} | {c["alternatives_count"]} | {c["var_presence"]}/{c["hke_presence"]} |')
    out += ['', '| 球队 | UID | +47 | +48 档案 ordinal → 归属 | 上季联赛 | 上季名次 | 已具名声望参照 |',
            '|---|---:|---:|---|---|---:|---:|']
    for t in doc['sample_checks']['teams']:
        owner = f'{t["owner"]["raw_value"]} → {t["owner_table"]} UID {t["owner_uid"]}'
        if t['nation_ordinal'] is not None:
            owner += f' → server/10 ordinal {t["nation_ordinal"]}'
        div = f'{t["last_division"]["raw_value"]} → UID {t["last_division_uid"]}' if t['last_division_uid'] else '0xffffffff（无）'
        out.append(f'| {t["name"]} | {t["uid"]} | {t["route"]["raw_value"]} | {owner} | {div} | {t["last_position"]} | {t["reputation_reference"]} |')
    alt = doc['sample_checks']['alternative_level_count_histogram']
    hke = doc['sample_checks']['hke_extra_byte_histogram']
    level, start, end = doc['sample_checks']['alternative_level_witness']
    out += ['', f'全量：TEAM flag 10 的 100,428 行路由值为 0；flag 11 的 502 行为 1。'
            f'`AdLe` 非空 {sum(n for k,n in alt.items() if k)} 行（如 UID {level["uid"]}：'
            f'首项原始级别 {level["raw_value"]}、起止 {start["raw_value"]}–{end["raw_value"]}），'
            f'HKE 额外字节实读 {sum(hke.values())} 次。原始样本和成员偏移见 JSON；不把样本相等当作 handler 证据。',
            '', '## 剩余 held 与阻塞地址', '',
            '`reader_va` 在可定位时为实际调用指令；仅知委派或无现库分支的占位不伪造读取点。', '']
    for table in doc['coverage']:
        out += [f'### `{table}`', '', '| 路径 | 实读行数 | 阻塞 VA | 原因 |', '|---|---:|---|---|']
        for r in doc['fields']:
            if r['table'] == table and r['status'] == 'held':
                e = r['evidence']
                vas = ', '.join(f'`{v}`' for v in e['blocking_vas'])
                out.append(f'| `{r["path"]}` | {r["observed_rows"]} | {vas} | {e["reason"].replace("|", "\\|")} |')
        out.append('')
    return '\n'.join(out) + '\n'


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--build', action='store_true', help='validate sources and write delta JSON and REPORT.md')
    mode.add_argument('--selftest', action='store_true', help='recompute and compare both outputs; record success in DONE.md')
    args = parser.parse_args(argv)
    try:
        if args.selftest:
            require((OUT / DELTA).is_file() and (OUT / REPORT).is_file(), 'run --build first')
        doc = build()
        files = {DELTA: dump(doc), REPORT: report(doc)}
        if args.build:
            OUT.mkdir(parents=True, exist_ok=True)
            (OUT / DONE).unlink(missing_ok=True)
            for name, text in files.items():
                save(OUT / name, text)
        else:
            for name, text in files.items():
                require((OUT / name).read_bytes() == text.encode('utf8'), f'{name}: deterministic rebuild differs')
            cmd = 'py -V:3.12 -B scripts/w6_02_comp_team_closure.py'
            save(OUT / DONE, '\n'.join(['# W6-02 验收', '',
                 f'- `{cmd} --build`：退出码 0，生成 `{DELTA}` 和 `{REPORT}`。',
                 f'- `{cmd} --selftest`：退出码 0，静态指令/4CC 与真实载荷交叉验证通过；JSON 与报告从输入重算后逐字节一致。',
                 '- 未启动游戏或编辑器，未重新导出函数；L4 = 0。', '']))
    except (Invalid, columns.ValidationError, wire.WireError) as exc:
        print(f'W6-02 validation failed: {exc}', file=sys.stderr)
        return 1
    except (OSError, KeyError, ValueError, pefile.PEFormatError, capstone.CsError) as exc:
        print(f'W6-02 fatal: {exc}', file=sys.stderr)
        return 2
    print('W6-02 ' + ('BUILD' if args.build else 'SELFTEST') + ' OK: ' + '; '.join(
        f'{t} {c["after"]["named"]} named/{c["after"]["internal"]} internal/{c["after"]["held"]} held'
        for t,c in doc['coverage'].items()) + '; L4=0')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
