#!/usr/bin/env python3
"""W6-05: reproduce the 899-code dictionary, AOM dispatch evidence and fixture traces."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import re
import sqlite3
import subprocess
import sys

import fm27_config as cfg
import w6_04_rules_aom_closure as prev
import w6_05_ida as ida
import w6_05_static as static
from w6_05_zh import ZH

OUT = ida.OUT
FILES = ('comps_dbc_all899_l3.json', 'details_aom_kinds_l3.json', 'fixture_partial_fields_l3.json', 'REPORT.md', 'DONE.md')
check = prev.check
wire = prev.wire
DROP_ROOT = {'', 'ftye', 'comp', 'year', 'file', 'desc', 'SubF'}
DROP_KEY = {'', 'id', 'DBID', 'DIBD'}


def children(node, context):
    tag, value = node
    if tag == 10:
        for raw, child in value:
            key = wire.id_text(raw).strip()
            yield raw, key, child[0], context
            yield from children(child, (*context, key))
    elif tag == 11:
        for child in value:
            yield from children(child, (*context, '[]'))


def comps_corpus(baseline):
    path = cfg.GAME_DIR / prev.COMPS_REL
    data = path.read_bytes()
    digest = prev.sha(data)
    check(digest == baseline['comps']['source_sha256'], 'comps.dbc differs from baseline input')
    check(data == (cfg.EDITOR_DIR / prev.COMPS_REL).read_bytes(), 'editor and game comps differ')
    archive = wire.Archive(data)
    check(archive.build() == data, 'comps.dbc archive reconstruction diff')
    all_codes, roots = Counter(), Counter()
    raws, tags, paths, samples = defaultdict(Counter), defaultdict(Counter), defaultdict(Counter), {}
    fixtures = []
    for idx, blob in archive.content.items():
        member = archive.entries[idx]['path']
        ast = wire.decode_v4(blob)
        check(wire.encode_v4(ast) == blob, f'wire reconstruction diff: {member}')
        if ast['kind'] == 'fixtures':
            fixtures.append((member, blob, ast))
            continue
        for root, node in ast['fields']:
            key = wire.id_text(root).strip()
            if key:
                roots[key] += 1
            if key in DROP_ROOT:
                continue
            for raw, code, tag, context in children(node, (key,)):
                if code in DROP_KEY:
                    continue
                all_codes[code] += 1
                raws[code][raw] += 1
                tags[code][tag] += 1
                paths[code]['/'.join(context)] += 1
                samples.setdefault((code, raw), member)
    usages = baseline['comps']['usage']
    check(all_codes == {r['code']: r['count'] for r in usages}, 'W5-02 rank population/frequency mismatch')
    check(all(roots[r['code']] == r['top_level_count'] for r in usages), 'W5-02 root count mismatch')
    ranks = [(k, v) for k, v in sorted(all_codes.items(), key=lambda r: (-r[1], r[0])) if k not in baseline['field_index']]
    check(len(ranks) == 899 and len(fixtures) == 68 and len(archive.content) == 1340, 'wrong corpus coverage')
    detail = {code: dict(freq=freq, top_level_freq=roots[code], raw_codes=[
                           dict(hex=h, observations=n, example_member=samples[code,h]) for h,n in sorted(raws[code].items())],
                       value_type=[dict(tag=t, wire_type=wire.NAMES[t], occurrences=n) for t,n in sorted(tags[code].items())],
                       owner_contexts=[dict(path=p, observations=n) for p,n in sorted(paths[code].items(),key=lambda r:(-r[1],r[0]))[:8]])
              for code,freq in ranks}
    return digest, detail, fixtures


def registries(s, codes):
    main, n = s.registry()
    unlabelled = set(s.anchors['registry_calls']) - {r['va'] for rows in main.values() for r in rows}
    check(n == 1397 and unlabelled == {'0x140795c06'}, 'primary registry coverage mismatch')
    check(s.data('140795bfd', 6) == b'\x41\xb8dmmf', 'unlabelled fmmd immediate changed')
    exact = {}
    for code, row in codes.items():
        pool = {r['hex'] for r in row['raw_codes']}
        exact[code] = [r for r in main[code] if r['code_raw'].encode('ascii').hex() in pool]
    return exact, n


def alt_registration(s, code, pool):
    fn, imm, call, name, zh = static.ALT_REG[code]
    raw = code.encode('ascii')
    check(raw.hex() in pool and s.data(imm, 6) == b'\x41\xb8' + raw[::-1], 'supplemental registry immediate mismatch')
    dec = next((line.strip() for line in s.decomp(fn).splitlines()
                if f', "{name}", {int.from_bytes(raw,"big")}, 0);' in line and 'sub_140818470(' in line), None)
    check(dec and 'call    sub_140818470' in s.assembly(fn).get('0x'+call, ''), f'no supplemental registration for {code}')
    return dict(**s.site(fn, call, dec), name=name, meaning_zh=zh, immediate_va='0x'+imm, code_raw=code)


def checked_scan(s, keys):
    scan = ida.js(ida.IDA / 'scan.json')
    check(scan['binary_sha256'] == s.anchors['binary_sha256'] and set(scan['hits']) == set(keys)
          and set(scan['raw_hits']) == set(keys), 'outdated missed-key scan')
    sections = [(s.base+sec.VirtualAddress, sec.Name.rstrip(b'\0').decode(), sec.get_data(ignore_padding=True))
                for sec in s.pe.sections if sec.Characteristics & 0x20000000]
    check(scan['sections'] == [dict(name=name, va=hex(base), size=len(blob)) for base,name,blob in sections],
          'executable section scan extent changed')
    for key in keys:
        raw = bytes.fromhex(key)
        # Independent count for non-self-overlapping 4CCs, plus an exact fallback.
        exact_counts = sum(sum(1 for _ in ida.raw_offsets(blob,p)) if any(p[:i] == p[-i:] for i in (1,2,3)) else blob.count(p)
                           for _,_,blob in sections for p in {raw,raw[::-1]})
        check(exact_counts == scan['raw_hits'][key] >= len(scan['hits'][key]), f'raw hit count mismatch {key}')
        for va, r in scan['hits'][key].items():
            pattern = bytes.fromhex(r['bytes'])
            check(pattern in (raw, raw[::-1]) and int.from_bytes(pattern,'little') == r['immediate_u32']
                  and s.data(r['byte_va'], 4) == pattern, f'wrong immediate hit for {key}: {va}')
            check(int(va,16) <= int(r['byte_va'],16) < int(va,16)+15, f'invalid instruction/byte VAs for {key}')
    return scan


def rules(s, digest, corpus, exact, n, scan):
    old = ida.js(prev.OUT / 'comps_dbc_internal_codes_l3.json')
    check(old['binary_sha256'] == s.anchors['binary_sha256'], 'W6-04 binary changed')
    check([(r['code'],r['freq']) for r in old['codes']] == [(c, corpus[c]['freq']) for c in list(corpus)[:220]],
          'W6-04 Top 220 does not match independent replay')
    out = []
    translations = prev.ev.ZH | ZH
    for rank, (code, row) in enumerate(corpus.items(), 1):
        use_evidence = []
        label = 'unknown'
        zh = '未知'
        status = 'unknown'
        note = None
        registrations = exact[code]
        pool = {r['hex'] for r in row['raw_codes']}
        if registrations:
            check(len({r['name'] for r in registrations}) == 1 and code in translations, f'ambiguous or untranslated {code}')
            label = registrations[0]['name']
            zh = translations[code]
            status = 'registered_name'
        elif code in static.ALT_REG:
            r = alt_registration(s, code, pool)
            registrations = [r]
            label = r['name']
            zh = r['meaning_zh']
            status = 'registered_name'
        if code in prev.ev.RULE_SITES:
            fn, va, excerpt, why = prev.ev.RULE_SITES[code]
            site = s.site(fn, va, excerpt)
            check(re.search(rf'\b{prev.cc(code):x}h\b', site['instruction'], re.I), f'wrong 4CC at {va}')
            site['interpretation'] = why
            use_evidence.append(site)
            if code in prev.ENGINE_NAMES:
                label = prev.ENGINE_NAMES[code] if code not in static.ALT_REG else label
                zh = prev.ev.ZH[code]
                status = 'generic_role_verified' if code != 'stgn' else 'static_use_verified'
            elif status == 'registered_name':
                status = 'static_use_verified'
        if code in static.EXTRA_RULES:
            label, zh, status, note, anchors = static.EXTRA_RULES[code]
            for fn, va, excerpt in anchors:
                if excerpt is None:
                    k = int.from_bytes(code.encode('ascii'), 'big')
                    excerpt = next(line.strip() for line in s.decomp(fn).splitlines() if str(k) in line)
                use_evidence.append(s.site(fn, va, excerpt))
        if code == 'stgn':
            use_evidence.extend([s.site('140600cf0','140600d13','result = 1937008494;'),
                                 s.site('140601cb0','140601cd8','sub_1407417C0(v3, v6)')])
        obs = None
        if not exact[code]:
            by_key = {k: dict(raw_pattern_hits=scan['raw_hits'][k], immediate_hits=scan['hits'][k]) for k in pool}
            obs = dict(method='exact four bytes in on-wire and reversed order; PE executable sections; candidate instruction operands checked with IDA',
                       keys={k:by_key[k] for k in sorted(by_key)}, applied_to='not hit by primary registration',
                       limitation='Immediate existence alone is not a semantic binding; absence cannot exclude computed keys or indirection.')
        evidence = registrations + use_evidence
        first_hit = min((va for k in pool for va in scan['hits'].get(k, {})), default=None)
        stop = (use_evidence[-1]['va'] if use_evidence else registrations[-1]['va'] if registrations else
                first_hit or '0x14081850c')
        out.append(dict(code=code, rank=rank, **row, status=status, owner_class='unknown',
                        meaning_en=label, meaning_zh=zh, interpretation=note,
                        va=evidence[0]['va'] if evidence else first_hit,
                        stop_va=stop,
                        register_evidence=registrations, use_evidence=use_evidence, nonprimary_scan=obs))
    check(len(out) == len({r['code'] for r in out}) == 899, 'dictionary cardinality mismatch')
    check(sum(bool(r) for r in exact.values()) == 870, 'primary registry scope mismatch')
    check(all(r['meaning_zh'] != '未知' for r in out if r['status'] != 'unknown'), 'untranslated confirmed role')
    check([r['code'] for r in out if r['status'] == 'unknown'] == ['cann','idms','\x16�}','stan','CHst','YDpH','ifmh','vrvr'],
          'unknown set changed; review before accepting')
    return dict(archive_sha256=digest, population=899, members=1340, rule_members=1272, member_roundtrip_diff_bytes=0,
                frequency_definition='W5-02 nested count exclusions; rank by descending count then case-sensitive code',
                raw_key_notes='十六进制为实际磁盘码；显示码中的 � 是 ASCII 替换字符，不能重编码回磁盘。',
                type_evidence='Wire tags are L1 observations, not static declarations.', verified_registry_calls=n,
                primary_matches=sum(bool(r) for r in exact.values()), supplemental_matches=len(static.ALT_REG),
                outside_label_population=s.site('140795a90', '140795c06', 'sub_140818470(v1388, &word_141CF1C90, 1718447460, 0);'),
                executable_scan_sections=scan['sections'], status_counts=dict(Counter(row['status'] for row in out)),
                registry_boundary=s.site('140818470', '14081850c', '*(_DWORD *)(*(_QWORD *)a1 + 12LL) = a3'),
                context_boundary='English registry label / static use is not proof of the C++ owner or all evaluations. Contexts are observed wire paths.',
                codes=out)


def aom(s):
    old = ida.js(prev.OUT / 'details_aom_l3.json')
    observed = prev.details_report(s)
    check(observed['samples'] == old['samples'], '22-sample evidence differs from W6-04')
    samples = observed['samples']
    checks = Counter((row['source_family'], row['tail']['count']) for row in samples)
    check(checks == {('Editor 27',0):1, ('Football Manager 2024',1):21}, 'unexpected sample families/entry counts')
    kinds = Counter()
    histogram = defaultdict(Counter)
    for sample in samples:
        tail = sample['tail']
        for item in tail['entries']:
            kinds[item['kind']] += 1
            histogram[item['kind']][item['payload_u64']] += 1
    check(kinds == {2:21} and histogram[2] == {'0x0110000134eb2875':20,'0x01100001344ea3af':1}, 'tail observed counts mismatch')
    # Keep archive/member provenance and offsets; metadata/profile strings are not needed here.
    view = ('source_family','archive','archive_sha256','member','member_sha256','member_size','diff_bytes','tail')
    return dict(**static.aom_static(s), count=22, format='moa. v4', tail=observed['tail'],
                counts_by_source=[dict(source=f, items_per_file=n, files=v) for (f,n),v in sorted(checks.items())],
                kind_distribution=[dict(kind=k, entries=n, payload_histogram=dict(sorted(histogram[k].items()))) for k,n in sorted(kinds.items())],
                samples=[{k:row[k] for k in view} for row in samples],
                sampling_limit='21 FM24 samples are not 21 independent kinds; FM27 sample is empty. Runtime evidence remains L4=0.')


def fixture(s, members):
    fields = static.fixture_static(s)
    stats = {f['name']:Counter() for f in fields}
    inventory, nonzero = [], []
    for member, data, ast in members:
        fid, rows = prev.decode_fixture(data)
        check(member.endswith(f'/fixtures_{fid}.dbc') and prev.encode_fixture(fid, rows) == data, f'fixture mismatch {member}')
        check(ast['rows'] == [data[i:i+25].hex() for i in range(17,len(data),25)], f'fixture row coverage mismatch {member}')
        for i,row in enumerate(rows):
            for key,h in stats.items():
                h[row[key]] += 1
            if row['fixture_flag_byte']:
                start=17+i*25
                nonzero.append(dict(member=member,index=i,offset=start,raw_hex=data[start:start+25].hex(), fields=row))
        inventory.append(dict(member=member, fixture_id=fid, count=len(rows), sha256=prev.sha(data), diff_bytes=0))
    check(len(inventory) == 68 and sum(r['count'] for r in inventory) == 16724, 'fixture total mismatch')
    check(stats['context_override'] == {-1:16724} and stats['fixture_flag_byte'] == {0:16723,6:1}, 'fixture context/priority sample mismatch')
    check(len(stats['sequence_byte']) == 47 and stats['sequence_byte'][255] == 510, 'fixture sequence sample mismatch')
    for f in fields:
        f['histogram'] = [dict(value=k, records=v) for k,v in sorted(stats[f['name']].items())]
        if f['name'] == 'sequence_byte':
            with sqlite3.connect(prev.WAREHOUSE.as_uri() + '?mode=ro&immutable=1', uri=True) as db:
                names = db.execute('''SELECT c.uid, l.text FROM comps c JOIN lang_en l ON l.row_key = c.uid
                    WHERE l.table_type = 25 AND l.slot = 's0' AND c.uid IN (?,?,?) ORDER BY c.uid''',
                    f['gated_competition_ids']).fetchall()
            check([uid for uid,_ in names] == f['gated_competition_ids'], 'sequence competition UID join changed')
            f['l2_names'] = dict(source='W2-03 warehouse comps.uid → lang_en[table_type=25,slot=s0]',
                                 matches=[dict(uid=uid,name=name) for uid,name in names])
    return dict(record_bytes=25, members=68, records=16724, diff_bytes=0, layout=fields,
                common_reader=s.site('140a3f1b0','140a3f8ce'), nonzero_priority_sample=nonzero, inventory=inventory,
                scope='L1 samples + L3 code; no execution or editor load.')


def report_md(r, a, f):
    stats = r['status_counts']
    unknown = ', '.join(f'`{x["raw_codes"][0]["hex"] if not x["code"].isascii() else x["code"]}`' for x in r['codes'] if x['status']=='unknown')
    return f'''# W6-05 · comps.dbc、details.aom 与 fixture

`editor.exe` SHA-256 `{r['binary_sha256']}`，基址 `{r['image_base']}`。仅只读文件与静态分析，**L4 = 0**。

## comps.dbc

- 1,340 个成员逐一重建，无字节差异。按 W5-02 规则独立复现 **899** 名次和频次，包括 Rank 221–899 的 **679** 条；保留原始 4CC 十六进制。主注册表 `0x140795a90 → 0x140818470` 的 **{r['verified_registry_calls']}** 个具名调用全部交叉核验；另有一个 `fmmd` 非字面量注册（`0x140795c06`），不在 899 条内。主表命中 **{r['primary_matches']}** 条。另核验 **{r['supplemental_matches']}** 个补充注册，中文逐项对应实际标签或明确的静态用途。
- 字典状态：`{stats}`。完全保留未知：{unknown}。无命中的确切搜索范围、存在但未绑定的使用点和停止 VA 均逐条列出；不把无字面命中解释为代码不存在。
- Top 220 的 `cont`：补充注册 `0x1400ac573` 给出通用别名 `contents`；规则引用分派 `0x140600d2b` 是库表 5（W2-03 `continents`）。`CCin`：`0x14015308a` 写入，`0x140e2d3c0` 检查 0xff，`0x140e2d5b6` 落到日期对象 +40，`0x140e2d6c5` 按有符号字节排序；正式全名及枚举仍未确认。

## details.aom

- 写端 `0x140257d10 → 0x140355db0 → 0x140229d00` 查 **DISTRIBUTION_MANAGER**，不是按 `LEAGUE_DATA_UPDATE_TYPE_HANDLER` 名称分支。构造器 `0x1402295e0` 确认键 **1=None、2=Steamworks、3=Epic、11=PlayFab**；四种账号 vtable 的写入转换槽 +64 均返回原 qword。Steam 用户 ID 源见 `0x1403f338f`；Epic EOS Product User ID 派生见 `0x1403fd1b0`；PlayFab Entity.Id 派生见 `0x140406a01`。None 的非空载荷域未证实。
- Kind 0 是 v3 兼容标签；`0x140356100` 有 5→4 条件迁移及 11→9 迁移，不是这些值都有 handler 注册的证据。无查表对象时写端走 `0x140355eb0` 原样写，不能据此断言读端接受所有值。
- 读端从 `0x142347163` 经 `0x142a98761` 到 `0x1426c8065`，随后通过数个跳板回到 **`{a['reader']['stop_va']}`** 的栈交换/返回；已解析旧停止点 `0x1423471b3` 的静态边。仍未恢复真正读端分派和未知 kind 行为。
- 22 个实档逐个解包、重建：1 个 FM27 尾块为空，21 个 FM24 尾块各含一个 kind 2（2 个不同 payload）。全部 diff=0。

## Fixture 25B

- **68** 块、**16,724** 条，逐条复核原字节；三个字段的完整直方图写入 JSON。
- `fixture_flag_byte` 实为优先级加值：`0x140bb0cf6` 的两个 vtable 指向 `0x1410c24c0`，保存完整 DL 并清缓存；`0x1410bf45b` 把它加到基础优先级。观察 0×16,723、6×1；不是按位解析。
- `context_override`：`0x140a3fd21` 的 0xff 由调用者补值（配置 +479 或 0），`0x140bb0ce1` 存入 +63。`sequence_byte`：三条生成路径写 +59，`0x1410c8217` 在满足赛事/阶段条件时填入 +58；三个赛事 UID 与英文名称已用 W2-03 交叉核验。两者业务枚举仍是 partial；样本不用于宣称 `sequence_byte=255` 的完整含义。

每条静态证据含精确 VA、反编译摘录（或标明纯汇编）及可复核 PE 字节。注册名不等于运行时字段 owner。`--selftest` 重放真实档案、负例、静态锚点与产物一致性，不将 held 项或 L4 当成已验收语义。
'''


def done_md(r, a, f):
    return '''# W6-05 验收清单

- [x] 899 条（含新增 679 条），精确磁盘 4CC、频次和登记/使用点证据。
- [x] 22 个 `details.aom` 样本及已证实的写端 handler / 迁移分支。
- [x] 3 个 fixture 字段追踪；68 块 16,724 条逐字节闭合。
- [x] 未闭合项按 `unknown` / `partial` / 停止 VA 单独保留；L4=0。

```text
py -V:3.12 -B scripts/w6_05_comps_full_codes.py --build
py -V:3.12 -B scripts/w6_05_comps_full_codes.py --selftest
```

验收条件：上述两命令均返回 0。已知边界见同目录 `REPORT.md`。
'''


def collect(s, keys):
    ida.put(ida.WORK/'raw_keys.json', ida.dump(keys))
    target = ida.IDA / 'scan.json'
    incomplete = not target.is_file() or set(ida.js(target)['hits']) != set(keys)
    tables = [*static.FIX_VTABLES, *static.AOM_DISTRIBUTIONS.values(), *static.AOM_ACCOUNTS.values()]
    tablefile = ida.IDA/'tables.json'
    need_tables = not tablefile.is_file() or not set(tables).issubset(ida.js(tablefile))
    extra = [fn for fn in static.VA_TARGETS if not s.local(fn)]
    if incomplete or need_tables or extra:
        subprocess.run(cfg.python_cmd(str(cfg.SCRIPTS_DIR/'w6_05_ida.py'), *extra,
                        *(['--table', *tables] if need_tables else []),
                        *(['--scan'] if incomplete else []), '--selftest'), check=True)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument('--build', action='store_true', help='reconstruct corpus and emit reports in the W6-05 task directory')
    group.add_argument('--selftest', action='store_true', help='read-only full input replay, evidence and reports comparison')
    opt = p.parse_args(argv)
    for file in FILES:
        ida.safe(OUT/file)
    baseline = ida.js(prev.DICT)
    digest, corpus, fixtures = comps_corpus(baseline)
    # Registry paths are always W6-04, but helper C/ASM is selected by fixed reviewed ownership below.
    s = static.Static()
    exact, n = registries(s, corpus)
    keys = sorted({k['hex'] for c,r in corpus.items() if not exact[c] for k in r['raw_codes']})
    if opt.build:
        collect(s, keys)
    scan = checked_scan(s, keys)
    data = [rules(s,digest,corpus,exact,n,scan), aom(s), fixture(s,fixtures)]
    data = [dict(schema_version=1,binary='editor.exe',binary_sha256=s.anchors['binary_sha256'], image_base=hex(s.base), l4=0, **r) for r in data]
    outputs = [*map(ida.dump,data),report_md(*data),done_md(*data)]
    if opt.build:
        for name, content in zip(FILES,outputs,strict=True):
            ida.put(OUT/name,content)
    else:
        prev.parser_tests()
        for name, content in zip(FILES,outputs,strict=True):
            check((OUT/name).read_text(encoding='utf-8') == content, f'output stale or corrupt: {name}')
    print(f'{"BUILD" if opt.build else "SELFTEST"} OK | 899 codes | 22 AOM samples | 68 fixture blocks / 16724 rows | L4=0')
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (prev.CheckError, ValueError) as exc:
        print(f'Validation failed: {exc}', file=sys.stderr)
        sys.exit(1)
    except (OSError, RuntimeError, ImportError, sqlite3.Error, subprocess.CalledProcessError) as exc:
        print(f'Fatal error: {exc}', file=sys.stderr)
        sys.exit(2)
