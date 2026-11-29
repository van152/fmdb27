"""Audit FM27 numbered-table identities and cross-table references read-only."""
from __future__ import annotations

import argparse
from array import array
from functools import lru_cache
from hashlib import sha256
import json
import sys
import time

import fm27_config as cfg
import numpy as np
import w2_01_fm27_reader as w2
from w3_01_table_roundtrip import OUT, archives, programs, publish, require

RESULT = OUT / 'fk_graph_79tables.json'
NULL = 0xffffffff
PERSON = 'basic_people'
# Independently identified ordinal fields (FM24 t142 code-corroborated
# Cnat/Ccty; FM27 0x1408c9f00 still reads the five compact fields in order).
ANCHORS = {(f'{a}/3', f'{flag}/{path}'): (f'server/{target}', 'ordinal', code)
           for a in ('server', 'client') for flag, shift in ((0, 0), (12, 1))
           for path, target, code in ((shift, 10, 'Cnat'), (shift+4, 2, 'Ccty'))}
ANCHORS.update({(src, col): (dst, 'ordinal', evidence) for src, col, dst, evidence in (
    ('server/25', '0/10', 'server/5', 'editor.exe 0x1407ee200: continent lookup/compact value at this+88'),
    ('server/25', '0/11', 'server/10', 'editor.exe 0x1407ee200: nation lookup/compact value at this+96; cnat at 0x14080b800'),
    ('client/25', '0/41', 'server/5', 'value-for-value equality with server/25 0/10, same row UIDs'),
    ('client/25', '0/42', 'server/10', 'value-for-value equality with server/25 0/11, same row UIDs'),
    ('server/3', '0/17', 'server/21', 'stadium-city join against club city; see relationship_checks'),
    ('server/3', '12/18', 'server/21', 'same join on flag 12, with the W2 leading u32'),
    ('server/21', '0/72', 'server/2', 'stadium-city join against club city; see relationship_checks'),
    ('client/21', '0/2', 'server/2', 'value-for-value equality with server/21 0/72, same row UIDs'),
    ('server/24', '10/27', 'server/3', 'club team parent lookup by ordinal; see UID relationship_checks'),
    ('server/24', '11/48', 'server/9', 'national team parent lookup by ordinal; see UID relationship_checks'),
    ('server/9', '0/61', 'server/10', 'two containers per nation, first shares UID; see relationship_checks'),
    ('client/9', '0/8', 'server/10', 'value-for-value equality with server/9 0/61, same row UIDs'),
    ('server/71', '0/0', PERSON, 'editor.exe 0x140fae700 primary compact ref; person-grouped history chains'),
    ('server/71', '0/1', 'server/3', 'editor.exe 0x140fae700 compact ref; previous destination matches next origin'),
    ('server/71', '0/2', 'server/3', 'editor.exe 0x140fae700 compact ref; next origin matches previous destination'),
)})


def key(a, tid):
    return f'{a.arch}/{tid}'


def digest(values):
    return sha256(values.astype('<u4', copy=False).tobytes()).hexdigest()


def vector(b, n, off, stride, dtype='<u4'):
    return np.ndarray((n,), dtype=dtype, buffer=b, offset=off, strides=(stride,))


def people_domain():
    from ext1_basic_people import decode_payload, WIDTHS, HEADER, FOOTER, EXPECTED_ROWS
    raw, meta = decode_payload(cfg.dat_path('basic_people_db.dat'))
    n, reserved = HEADER.unpack_from(raw)
    require(n == EXPECTED_ROWS and reserved == 0, 'wrong basic_people header')
    ids = np.empty(n, dtype=np.uint32)
    p = HEADER.size
    end = len(raw)-FOOTER.size
    for i in range(n):
        require(p+2 <= end and raw[p] == 0x11 and raw[p+1] in WIDTHS, 'invalid basic_people row')
        p += WIDTHS[raw[p+1]]
        require(p <= end, 'basic_people row overrun')
        ordinal, _, uid = w2.IDENT(raw, p-12)
        require(ordinal == i, 'basic_people ordinal mismatch')
        ids[i] = uid
    require(p == end and FOOTER.unpack_from(raw, p)[:2] == (0, 1), 'basic_people footer mismatch')
    return ids, meta['payload_sha256']


def identities(opened):
    by_ordinal, metadata = {}, {}
    for a in opened:
        for tid in sorted(a.entries):
            k = key(a, tid)
            raw = a.payload(tid)
            state = {}
            n, _ = w2._header(raw)
            ids = np.fromiter((r['uid'] for r in w2._walk(a, tid, raw, state, False, True)),
                              dtype=np.uint32, count=-1)
            require(ids.size == n and state['footer_closed'], f'{k}: identity scan incomplete')
            by_ordinal[k] = ids
            metadata[k] = dict(rows=n, payload_sha256=sha256(raw).hexdigest(), dbid_equal_uid_rows=n)
    ids, sha = people_domain()
    by_ordinal[PERSON] = ids
    metadata[PERSON] = dict(rows=int(ids.size), payload_sha256=sha, external_target_only=True)
    domains = {k: np.unique(ids) for k, ids in by_ordinal.items()}
    for k, uids in domains.items():
        metadata[k].update(distinct_uid=int(uids.size), duplicates=int(by_ordinal[k].size-uids.size),
                           uid_min=int(uids[0]) if uids.size else None, uid_max=int(uids[-1]) if uids.size else None,
                           uid_sha256=digest(uids), ordinal_uid_sha256=digest(by_ordinal[k]))
        if k != PERSON:
            metadata[k]['dbid_sha256'] = digest(uids)
    return by_ordinal, domains, metadata


@lru_cache(maxsize=None)
def collector(ops, flag):
    """Compile an independently instrumented cursor using the W2 grammar.

    Vector occurrence indices collapse to '*'; branch indices remain distinct.
    Length/count/tag words are inventoried separately from reference candidates.
    """
    labels = {}
    code = ['def walk(b, p, buckets, I=I, H=H):']
    serial = 0

    def slot(path, role):
        label = '/'.join(map(str, (flag,)+path))
        if role in ('lo32', 'hi32'):
            label += ':'+role
        index = len(labels)
        labels[label] = (index, role)
        return f'buckets[{index}].append'

    def emit(block, path, ind):
        nonlocal serial

        def add(line):
            code.append(ind+line)

        advance = 0
        for j, op in enumerate(block):
            k = path+(j,)
            if isinstance(op, int) and op not in (4, 8):
                advance += op
                continue
            if advance:
                add(f'p += {advance}')
                advance = 0
            if op == 4:
                add(f'{slot(k, "scalar")}(I(b,p)[0])')
                add('p += 4')
                continue
            if op == 8:
                add(f'{slot(k, "lo32")}(I(b,p)[0])')
                add(f'{slot(k, "hi32")}(I(b,p+4)[0])')
                add('p += 8')
                continue
            if isinstance(op, tuple) and op[0] == 'held':
                add(f'raise WireError({op[1]!r})')
                continue
            serial += 1
            var = f'n{serial}'
            kind, width, body = ('s', 4, ()) if op == 's' else op
            read = {1:'b[p]', 2:'H(b,p)[0]', 4:'I(b,p)[0]'}[abs(width)]
            add(f'{var} = {read}')
            if abs(width) == 4:
                add(f'{slot(k, "control_"+kind)}({var})')
            add(f'p += {abs(width)}')
            if width < 0:
                bound = 1 << (abs(width)*8-1)
                add(f'if {var} >= {bound}: {var} -= {2*bound}')
            if kind == 's':
                add(f'p += {var}')
            elif kind == 'v':
                add(f'for _ in range({var}):')
                emit(body, k+('*',), ind+'    ')
            elif kind in ('if', 'tag', 'switch'):
                for i, (test, sub) in enumerate(body):
                    add(f'if {var} {"== " + str(test) if kind == "switch" else test}:')
                    emit(sub, k+(i,), ind+'    ')
            else:
                raise w2.WireError(f'unsupported scan operation {kind}')
        if advance:
            add(f'p += {advance}')
        if not block:
            add('pass')

    emit(ops, (), '    ')
    code.append('    return p')
    env = dict(I=w2.UINT[4], H=w2.UINT[2], WireError=w2.WireError)
    exec('\n'.join(code), env)
    return labels, env['walk']


def columns(a, tid, b):
    n, end = w2._header(b)
    mode, spec, flags, _, _ = w2._profiles()[a.arch, tid]
    if mode == 'fixed':
        stride = w2._fixed(spec).size
        p = w2.HEADER+1
        for j, width in enumerate(spec):
            name = f'{flags[0]}/{j}'
            if width == 4:
                yield name, 'scalar', vector(b, n, p, stride)
            elif width == 8:
                yield name+':lo32', 'lo32', vector(b, n, p, stride)
                yield name+':hi32', 'hi32', vector(b, n, p+4, stride)
            p += width
    elif mode == 'variable':
        by_flag = {}
        for flag, ops in programs(a.arch, tid).items():
            labels, walk = collector(ops, flag)
            by_flag[flag] = labels, walk, [array('I') for _ in labels]
        for row in w2._walk(a, tid, b, {}, False, True):
            _, walk, buckets = by_flag[row['flag']]
            require(walk(b, row['offset']+1, buckets) == row['end_offset']-12,
                    f'{key(a, tid)}: column cursor mismatch')
        for labels, _, buckets in by_flag.values():
            for name, (index, role) in labels.items():
                yield name, role, np.frombuffer(buckets[index], dtype=np.uint32)
    else:
        require(mode == 'empty' and end == w2.HEADER, 'unexpected column profile')


def membership(values, domain):
    if not domain.size:
        return np.zeros(values.size, dtype=bool)
    at = np.searchsorted(domain, values)
    return domain[np.minimum(at, domain.size-1)] == values


def edge(src, col, role, target, target_key, distinct, counts, valid, sentinels, tier, evidence):
    bad = ~valid
    total = int(counts.sum())
    missing = int(counts[bad].sum())
    vals, freq = distinct[bad], counts[bad]
    return dict(source=src, column=col, wire_role=role, target=target, target_key=target_key,
                present=total, sentinel_count=sentinels, resolved=total-missing,
                hit_rate=(total-missing)/total if total else None, confidence=tier, evidence=evidence,
                dangling_occurrences=missing, dangling_distinct=int(vals.size),
                dangling_values=[[int(v), int(n)] for v, n in zip(vals, freq)])


def uid_profiles(domains):
    return {k: np.bincount((domain >> 16).astype(np.intp), minlength=65536) for k, domain in domains.items()}


def infer(src, col, role, values, by_ordinal, domains, pages):
    unique, count = np.unique(values, return_counts=True)
    present = unique != NULL
    sentinels = int(count[~present].sum())
    distinct, counts = unique[present], count[present]
    high = distinct >= 65536
    doc = dict(path=col, role=role, occurrences=int(values.size), non_null=int(counts.sum()),
               distinct=int(distinct.size), min=int(distinct[0]) if distinct.size else None,
               max=int(distinct[-1]) if distinct.size else None, all_values_sha256=digest(unique))
    anchor = ANCHORS.get((src, col))
    if anchor is not None and values.size:
        dst, kind, evidence = anchor
        valid = distinct < by_ordinal[dst].size
        require(int(counts[valid].sum()) >= 0.98*int(counts.sum()), f'{src} {col}: anchor contradicted')
        return doc, edge(src, col, role, dst, kind, distinct, counts, valid, sentinels,
                         'corroborated', evidence)
    if role.startswith('control') or counts.sum() < 32 or high.sum() < 2 or distinct.size < 3:
        return doc, None
    choices = []
    probe = distinct[high]
    for dst, domain in domains.items():
        if dst.startswith('client/') and dst.replace('client/', 'server/') in domains:
            continue  # authoritative reference namespace; client compared separately
        if not domain.size or domain[-1] < probe[0] or domain[0] > probe[-1]:
            continue
        # A dense monotone UID domain (e.g. PERSON_HISTORY) cannot distinguish
        # an actual UID reference from a compact ordinal to an unrelated table.
        if domain.size / (int(domain[-1])-int(domain[0])+1) > 0.02:
            continue
        valid = membership(distinct, domain)
        matched = int(counts[valid].sum())
        if valid[high].sum() >= 2 and matched >= 0.95*int(counts.sum()) and valid.mean() >= 0.85:
            rare = valid & high & (pages[dst][distinct >> 16] <= 1310)
            choices.append((matched, dst, valid, int(rare.sum()), int(counts[rare].sum())))
    choices.sort(key=lambda c: (-c[0], c[1]))
    if (not choices or choices[0][0] < 0.99*int(counts.sum()) or choices[0][3] < 2
            or choices[0][4] < 0.01*int(counts.sum()) or (len(choices) > 1
            and choices[0][0]-choices[1][0] < 0.02*int(counts.sum()))):
        if choices:
            doc['held_uid_candidates'] = [[dst, hits, rare] for hits, dst, _, rare, _ in choices]
        return doc, None
    _, dst, valid, rare, rare_count = choices[0]
    found = edge(src, col, role, dst, 'uid', distinct, counts, valid, sentinels,
                 'statistical', 'whole-column UID membership, sparse high-UID pages and target separation')
    found.update(sparse_uid_distinct=rare, sparse_uid_occurrences=rare_count)
    return doc, found


def compare(by_ordinal, domains):
    pairs = []
    for c in sorted(k for k in domains if k.startswith('client/')):
        s = c.replace('client/', 'server/')
        require(s in domains, f'no counterpart for {c}')
        a, b = domains[s], domains[c]
        only_s, only_c = np.setdiff1d(a, b, assume_unique=True), np.setdiff1d(b, a, assume_unique=True)
        pairs.append(dict(server=s, client=c, same_uid_set=not (only_s.size or only_c.size),
                          same_ordinal_mapping=bool(np.array_equal(by_ordinal[s], by_ordinal[c])),
                          intersection=int(a.size-only_s.size),
                          server_only=int(only_s.size), client_only=int(only_c.size),
                          server_only_sha256=digest(only_s), client_only_sha256=digest(only_c),
                          server_only_sample=only_s[:20].tolist(), client_only_sample=only_c[:20].tolist()))
    require(len(pairs) == 20, 'expected 20 matching ID pairs')
    return pairs


def uid_overlaps(domains):
    """Nonempty cross-domain intersections; unlisted pairs are disjoint."""
    keys = list(domains)
    for i, a in enumerate(keys):
        v = domains[a]
        if not v.size:
            continue
        for b in keys[i+1:]:
            w = domains[b]
            if not w.size or v[-1] < w[0] or w[-1] < v[0]:
                continue
            if a.startswith('server/') and b == a.replace('server/', 'client/'):
                continue  # reported by compare()
            x, y = (v, w) if v.size <= w.size else (w, v)
            x = x[np.searchsorted(x, y[0]):np.searchsorted(x, y[-1], side='right')]
            hits = x[membership(x, y)]
            if hits.size:
                yield dict(left=a, right=b, intersection=int(hits.size), uid_sha256=digest(hits), sample=hits[:8].tolist())


def relationship_checks(selected, by_ordinal, team_flags):
    def col(src, name):
        return selected[src, name]

    checks = {}
    for a, b, client_col, server_col in ((21, 21, '0/2', '0/72'), (9, 9, '0/8', '0/61'),
                                         (25, 25, '0/41', '0/10'), (25, 25, '0/42', '0/11')):
        client, server = f'client/{a}', f'server/{b}'
        v = col(client, client_col)
        require(np.array_equal(by_ordinal[client], by_ordinal[server]) and np.array_equal(v, col(server, server_col)),
                f'{client}/{client_col}: projection contradicted')
        checks[f'{client} {client_col} projection'] = int(v.size)

    for flag, field, target, floor in ((10, '10/27', 'server/3', .98), (11, '11/48', 'server/9', 1.0)):
        v, ids = col('server/24', field), by_ordinal['server/24'][team_flags == flag]
        ok = v < by_ordinal[target].size
        matched = int((by_ordinal[target][v[ok]] == ids[ok]).sum())
        require(matched >= floor*v.size, 'team parent identity join contradicted')
        checks[f'TEAM flag {flag} parent UID join'] = dict(matches=matched, total=int(v.size),
                                                           in_range=int(ok.sum()))

    nation = col('server/9', '0/61')
    nation_ids, ntc_ids = by_ordinal['server/10'], by_ordinal['server/9']
    require(np.all(nation < nation_ids.size), 'NTC nation ordinal out of range')
    _, counts = np.unique(nation, return_counts=True)
    shared = nation_ids[nation] == ntc_ids
    require(counts.size == nation_ids.size and np.all(counts == 2) and
            np.array_equal(np.unique(nation[shared]), np.arange(nation_ids.size)), 'NTC nation join contradicted')
    checks['NTC nation mapping'] = dict(two_containers_per_nation=int(counts.size), matching_uid=int(shared.sum()))

    stadium_city = col('server/21', '0/72')
    comparisons = same = 0
    for flag, shift in ((0, 0), (12, 1)):
        city, stadium = col('server/3', f'{flag}/{4+shift}'), col('server/3', f'{flag}/{17+shift}')
        usable = (city != NULL) & (stadium < stadium_city.size)
        comparisons += int(usable.sum())
        same += int((stadium_city[stadium[usable]] == city[usable]).sum())
    require(comparisons > 1000 and same >= .85*comparisons, 'club/stadium city join contradicted')
    checks['club stadium city join'] = dict(matches=same, comparable=comparisons,
                                            note='different-city grounds are not counted as dangling')

    person, origin, dest = (col('server/71', f'0/{i}') for i in range(3))
    for i in (person, origin, dest):
        require(i.size == person.size, 'unaligned past transfer fields')
    comparable = (person[:-1] == person[1:]) & (dest[:-1] != NULL) & (origin[1:] != NULL)
    continuity = int((comparable & (dest[:-1] == origin[1:])).sum())
    require(continuity > 100000 and continuity >= .8*int(comparable.sum()), 'transfer history chain contradicted')
    checks['past transfer continuity'] = dict(matches=continuity, comparable=int(comparable.sum()))
    return checks


def audit():
    opened = list(archives())
    by_ordinal, domains, meta = identities(opened)
    pages = uid_profiles(domains)
    classes = {x['table_id']: [v['class_name'] for v in x['variants']]
               for x in json.loads(w2.FACTORY.read_bytes())['tables']}
    edges, selected = [], {}
    for a in opened:
        for tid in sorted(a.entries):
            src = key(a, tid)
            m = meta[src]
            m['classes'] = classes[tid]
            m['columns'] = []
            raw = a.payload(tid)
            if src == 'server/24':
                team_flags = np.fromiter((r['flag'] for r in w2._walk(a, tid, raw, {}, False, True)), dtype=np.uint8)
            last_low = None
            for col, role, values in columns(a, tid, raw):
                if (src, col) in ANCHORS:
                    selected[src, col] = values.copy()
                doc, found = infer(src, col, role, values, by_ordinal, domains, pages)
                if role == 'lo32':
                    last_low = col, values
                if (role == 'hi32' and last_low is not None and
                        last_low[0] == col.replace(':hi32', ':lo32') and np.array_equal(last_low[1], values)):
                    doc['same_values_as'] = last_low[0]
                    found = None  # one occurrence, not two dangling records
                m['columns'].append(doc)
                if found:
                    edges.append(found)
    checks = relationship_checks(selected, by_ordinal, team_flags)
    require(edges, 'no FK candidates verified')
    return dict(version=cfg.DB_VERSION, numbered_tables=len(meta)-1,
                numbered_rows=sum(v['rows'] for k, v in meta.items() if k != PERSON),
                method=dict(null='0xffffffff only; zero is retained', source='W2 wire grammar; no scanning untyped blobs',
                            paths='flag/op (branch index retained, vector element index collapsed to *)',
                            lanes='u64 halves are exploratory, not asserted to be independent u32 fields',
                            held='low-specificity/ambiguous columns are not promoted solely by dense ordinal membership',
                            dangling='exact unresolved occurrence counts per inferred edge; not proof a statistical edge is semantic'),
                domains=meta, edges=edges, relationship_checks=checks, uid_overlaps=list(uid_overlaps(domains)),
                dangling_by_confidence={tier: sum(e['dangling_occurrences'] for e in edges if e['confidence'] == tier)
                                        for tier in ('corroborated', 'statistical')},
                derived_edges=[dict(source='server/24', flag=11, target='server/10',
                                    via=['server/24 11/48 -> server/9', 'server/9 0/61 -> server/10'])],
                server_client=compare(by_ordinal, domains), L4=0)


def unit_test():
    v = np.array([0, 2, NULL], dtype=np.uint32)
    require(membership(v, v[:1]).tolist() == [True, False, False], 'membership fixture')
    ops = (4, ('v', 1, (4, 8)))
    labels, fn = collector(ops, 0)
    buckets = [array('I') for _ in labels]
    raw = bytes.fromhex('0100000001020000000300000004000000')
    require(fn(raw, 0, buckets) == len(raw) and [list(x) for x in buckets] == [[1], [2], [3], [4]],
            'nested column fixture')
    record = edge('a', '0', 'scalar', 'b', 'uid', v[:2], np.array([3, 2]),
                  np.array([True, False]), 1, 'test', 'fixture')
    require(record['dangling_values'] == [[2, 2]] and record['resolved'] == 3, 'dangling fixture')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--build', action='store_true')
    group.add_argument('--selftest', action='store_true', help='rerun audit and check synthetic regressions')
    args = parser.parse_args(argv)
    try:
        start = time.perf_counter()
        if args.selftest:
            unit_test()
        result = audit()
        if args.build:
            publish(RESULT, result)
        elif RESULT.exists():
            require(result == json.loads(RESULT.read_bytes()), 'build graph differs from replay')
        print(f"{result['numbered_tables']} tables, {len(result['edges'])} edges, {len(result['server_client'])} pairs; {time.perf_counter()-start:.2f}s")
        return 0
    except w2.WireError as exc:
        print(f'validation: {exc}', file=sys.stderr)
        return 1
    except (OSError, ImportError, ValueError, KeyError) as exc:
        print(f'fatal: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
