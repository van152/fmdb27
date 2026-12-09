"""离线复验。python -B verify_w2_d4.py，输出仅写在本文件所在目录。"""
import hashlib
import importlib.util
import json
import struct
import sys
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
import capstone
import pefile
import fm27_exact_ca_engine as E

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
W1 = ROOT / 'captures/wave1'
T25 = ROOT / 'legacy_mirror/fm27game/tracks/t25_ca_rca_engine/out'
MATRIX = ROOT / 'captures/wave2_dynamic/native_14x54_ca_matrix.json'
DB = ROOT / 'legacy_mirror/fm27db/reports/fm27_field_dictionary.json'
DLL = ROOT / 'bin/game_plugin.dll'
LEGACY = ROOT / 'legacy_mirror/fm27game/tracks/t29_fm27_formulas_reference_lib/out/fm27_original_formulas.py'
CODES = ('cr dr fn hd ls mr mv ps pn tk vs hn ae ca cm kc th an dc oo pt rf ft tc lf ri '
         'fl cs tm wr lt ec ro tp ac fk st sm pc jm ld dt bl br cy ag al im ij vt nf de cp cc').split()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def sha(path):
    with path.open('rb') as f:
        h = hashlib.sha256()
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
        return h.hexdigest()


def dump(name, data):
    (OUT / name).write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


def metrics(errors):
    n = len(errors)
    return dict(n=n, exact=errors.count(0), exact_rate=errors.count(0)/n,
                mae=sum(map(abs, errors))/n, max_abs=max(map(abs, errors)),
                histogram=dict(sorted(Counter(errors).items())))


def binary_evidence():
    pe = pefile.PE(str(DLL), fast_load=True)
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    at = {0x175916e:'lea r15, [r14 + 8]', 0x175947b:'call 0x175c030',
          0x1759482:'mov r8, qword ptr [rip + 0x41295c7]', 0x17594a7:'call 0x17581e0',
          0x17583ec:'movsx r12d, byte ptr [r12 + r11 + 0x17]',
          0x17582e1:'lea r9, [rip + 0x3740bf0]', 0x175841e:'cmp r13b, r12b',
          0x1758433:'cmp byte ptr [r14 + r11 + 0x17], 0x64',
          0x1758462:'cmp byte ptr [r14 + 0x2f], 0x64', 0x175846d:'cmp byte ptr [r14 + 0x30], 0x64',
          0x1759566:'cmp di, 0xb', 0x1759940:'mov r11d, edi',
          0x175c0ec:'cmp esi, 4', 0x175c0ef:'mov r9d, 3', 0x175c0f5:'cmovae r9d, esi',
          0x1759a57:'cmovl eax, ecx', 0x1759ad9:'ret'}
    evidence = {}
    for rva, expected in at.items():
        ins = next(md.disasm(pe.get_data(rva, 16), rva, count=1))
        actual = (ins.mnemonic + ' ' + ins.op_str).strip()
        require(actual == expected, f'{rva:#x}: {actual}')
        evidence[hex(rva)] = [ins.bytes.hex(), actual]
    require(struct.unpack('<15f', pe.get_data(0x4e98ed8, 60)) == E.FALLBACK, 'fallback')
    require(tuple(pe.get_data(0x4e98eae, 14)) == E.ORDER, 'position order')
    require(pe.OPTIONAL_HEADER.ImageBase == 0x180000000, 'ImageBase')
    pe.close()
    return evidence


def legacy_model():
    spec = importlib.util.spec_from_file_location('t29_reference', LEGACY)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def matrix_test(old):
    data = load(MATRIX)
    raw = load(T25/'weights_live_raw.json')
    extracted = load(T25/'weights_extracted.json')['weight_table']
    xml = {r['fourcc']:r for r in load(DB)['xml_only_fields']['rows']}
    attrs = []
    for i, (alias, code) in enumerate(zip(raw['attributes'], CODES, strict=True)):
        row = xml['PD'+code]
        require(row['xml_file'].endswith('/player.xml'), row['fourcc'])
        attrs.append(dict(index=i, alias=alias, fourcc=row['fourcc'], english=row['official_english_name'],
                          chinese=row['chinese_name'], player_offset=hex(0x15f+i)))
    require(len(attrs)==54 and len(set(CODES))==54, '54 unique attributes')
    positions = {}
    names = {E.POSITIONS[i] for i in E.ORDER}
    require(set(data)=={'base_50_bump_90','base_70_bump_90'} and
            all(set(group)==names for group in data.values()), 'matrix coverage')
    require(len(raw['records'])==14 and {r['position'] for r in raw['records']}==names and
            raw['entry_count']==15 and not extracted['SW']['available'], 'raw record coverage')
    errors, old_errors, delta_errors = [], [], []
    for r in raw['records']:
        name, p = r['position'], r['index']
        w = r['weights_int8']
        require(E.POSITIONS[p]==name and len(w)==54 and tuple(w)==E.WEIGHTS[p] and
                w==extracted[name]['weights_int8'] and w==old._WEIGHT_TABLE[p], 'weight mismatch '+name)
        info = dict(pos_idx=p, raw_int8=w, foot_fallback=E.FALLBACK[p],
                    free=[i for i,v in enumerate(w) if not v and i not in (24,25)],
                    peak_raw=[i for i,v in enumerate(w) if v==max(w)], probes={})
        positions[name] = info
        for b in (50,70):
            group = data[f'base_{b}_bump_90'][name]
            actual, deltas = group['rcas_at_90'], group['deltas_to_90']
            require(group['pos_idx']==p and len(actual)==len(deltas)==54, 'incomplete '+name)
            pos = [1]*15
            pos[p] = 20
            att = [b]*54
            att[24:26] = [50,100]
            base = E.ca_for_position(pos, att, 150, p)
            errors.append(base-group['base_rca'])
            old_errors.append(old.ca_for_position(pos,att,150,p)-group['base_rca'])
            for i, expected in enumerate(actual):
                x = att.copy()
                x[i] = 90
                v = E.ca_for_position(pos,x,150,p)
                require(expected-group['base_rca']==deltas[i], f'{name}/{b}/{i} capture delta')
                delta_errors.append(v-base-deltas[i])
                errors.append(v-expected)
                old_errors.append(old.ca_for_position(pos,x,150,p)-expected)
            info['probes'][str(b)] = dict(baseline_rca=group['base_rca'], rca_at_90=actual,
                delta_to_90=deltas, zero_delta=[i for i,v in enumerate(deltas) if v==0],
                max_delta_indices=[i for i,v in enumerate(deltas) if v==max(deltas)])
    library = dict(build=26797085, attributes=attrs, positions=positions, position_order=E.POSITIONS,
                   probe='单位置20，其余1，level=150，flags=0。两组左脚均50、右脚均100；探针对指定槽赋90。',
                   names_source='fm27db fm27_field_dictionary.xml_only_fields.rows / player.xml；中文沿用字典 chinese_name',
                   raw_source='T25 weights_live_raw / weights_extracted，列序由 T25 属性别名对应 player.xml 字段',
                   core_definition='peak_raw 为本位置最高原始权重的全部并列项；探针另列各基线最大增量。')
    return library, metrics(errors), metrics(old_errors), metrics(delta_errors)


def live_test(old):
    oracle = load(W1/'live_players_native_ca_oracle_2000.json')
    players = load(W1/'players_corpus_all.json')['players']
    corpus = {r['idx']:r for r in players}
    snap = W1/'live_snapshot'
    meta = load(snap/'players_sample.json')
    blob = (snap/'players_sample.bin').read_bytes()
    rows = oracle['rows']
    require(len(corpus)==len(players) and len({r['idx'] for r in rows})==len(rows)==oracle['count']==2000, 'idx coverage')
    errors, old_errors, stored_errors, residuals = [], [], [], []
    for row in rows:
        idx, p, level = row['idx'], row['best_pos_idx'], row['stored_ca']
        rec, player = meta[idx], corpus[idx]
        off = rec['bin_offset']
        pos = list(blob[off+0x150:off+0x15f]); attrs = list(blob[off+0x15f:off+0x195])
        require(pos==player['pos15'] and attrs==player['attrs54'] and
                row['uid']==rec['uid']==player['uid'] and rec['ptr']==player['ptr'] and
                p==player['best_pos_idx']==max(sorted(E.ORDER),key=pos.__getitem__) and
                (level,row['stored_pa'])==struct.unpack_from('<Hh',blob,off+0x264)==(player['ca'],player['pa']) and
                row['valuation_0x1f4']==player['valuation']==struct.unpack_from('<i',blob,off+0x1f4)[0], f'input link {idx}')
        expected = row['native_0x017590D0_rca']
        v = E.ca_for_position(pos,attrs,level,p)
        ov = old.ca_for_position(pos,attrs,level,p)
        errors.append(v-expected); old_errors.append(ov-expected); stored_errors.append(expected-level)
        if ov!=expected or v!=expected:
            mask = sum(bit for bit,r in zip(E.BITS,pos) if r>=15)
            total = sum(max(0,r-10) for bit,r in zip(E.BITS,pos) if bit)
            original = old.pos_slot_penalty
            try:
                old.pos_slot_penalty = E.pos_slot_penalty
                isolated = old.ca_for_position(pos,attrs,level,p)
            finally:
                old.pos_slot_penalty = original
            require(isolated == expected, f'penalty-only counterfactual {idx}')
            residuals.append(dict(idx=idx, mode=E.POSITIONS[p], mask=hex(mask), total=total, legacy_with_corrected_penalty=isolated,
                penalty_old=old.pos_slot_penalty(mask,total), penalty_corrected=E.pos_slot_penalty(mask,total),
                legacy=ov, model=v, native=expected))
    return metrics(errors), metrics(old_errors), metrics(stored_errors), residuals


def supplementary(old):
    data = load(W1/'native_oracles_wave1.json')
    penalty = data['pos_slot_penalty_0x0175C030']
    errors, old_errors = [], []
    for r in penalty:
        args = (r['mask'],r['sum_minus_10'])
        errors.append(E.pos_slot_penalty(*args)-r['penalty'])
        old_errors.append(old.pos_slot_penalty(*args)-r['penalty'])
    sweep = []
    for r in data['ca_solver_0x017590D0_synthetic']:
        p = r.get('pos_idx',12)
        pos = [1]*15
        pos[p] = 20
        if r['suite']=='weak_foot_sweep':
            attrs = [r['base_attr']]*54
            attrs[24:26] = [r['left_foot'],r['right_foot']]
        elif r['suite']=='st_single_attr_bump':
            attrs = [r['base']]*54
            attrs[24:26] = [50,100]
            attrs[r['attr_idx']] = r['val']
        else:
            require(r['suite']=='multi_pos_sweep','unknown suite')
            pos = r['pos15']; attrs = [70]*54; attrs[24:26] = [60,100]
        sweep.append(E.ca_for_position(pos,attrs,150,p)-r['native_rca'])
    return metrics(errors), metrics(old_errors), metrics(sweep)


def main():
    static = binary_evidence()
    old = legacy_model()
    library, synth, legacy_synth, deltas = matrix_test(old)
    live, legacy_live, stored, residuals = live_test(old)
    penalty, legacy_penalty, sweep = supplementary(old)
    passed = all(x['exact']==x['n']==n for x,n in ((synth,1540),(live,2000),(deltas,1512),(penalty,234),(sweep,205)))
    inputs = [DLL,MATRIX,DB,T25/'weights_live_raw.json',T25/'weights_extracted.json',LEGACY,
              W1/'players_corpus_all.json',W1/'live_players_native_ca_oracle_2000.json',W1/'native_oracles_wave1.json',
              W1/'live_snapshot/players_sample.json',W1/'live_snapshot/players_sample.bin',Path(E.__file__)]
    positions = library['positions']
    universal = set.intersection(*(set(r['free']) for r in positions.values()))
    field_free = set.intersection(*(set(r['free']) for n,r in positions.items() if n!='GK'))
    keeper_free = set(positions['GK']['free'])
    summary = dict(free_cells=sum(len(r['free']) for r in positions.values()), globally_free=sorted(universal),
                   keeper_only=sorted(field_free-keeper_free), outfield_only=sorted(keeper_free-field_free),
                   rounded_zero={name:{b:sorted(set(probe['zero_delta'])-set(r['free'])) for b,probe in r['probes'].items()}
                                 for name,r in positions.items()})
    result = dict(passed=passed, matrix=synth, independent_players=live, paired_deltas=deltas, matrix_summary=summary,
                  legacy_matrix=legacy_synth, legacy_players=legacy_live, legacy_residual_rows=residuals,
                  native_minus_stored=stored, wave1_penalty=penalty, legacy_wave1_penalty=legacy_penalty,
                  wave1_sweep=sweep, raw_weight_cells=sum(len(r['raw_int8']) for r in library['positions'].values()),
                  static_instructions=static, sha256={p.relative_to(ROOT).as_posix():sha(p) for p in inputs})
    dump('verification.json',result)
    require(passed, '原生重放存在残差，详见 verification.json')
    dump('fm27_14x54_attr_weights_verified.json',library)
    print(json.dumps({k:result[k] for k in ('passed','matrix','independent_players','legacy_residual_rows','wave1_sweep','legacy_wave1_penalty')},ensure_ascii=False))


if __name__=='__main__':
    main()
