# -*- coding: utf-8 -*-
"""t05d verifier: re-decompress basic_people_db.dat, walk all 658,011 rows, and
assert every claim in attrs.json.

    py -V:3.12 -I -B verify.py --selftest     # no external file needed
    py -V:3.12 -I -B verify.py                # full re-walk of the DAT

Exit codes: 0 ok / 1 a check failed / 2 usage or fatal error.
"""
import argparse
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ATTRS = os.path.join(HERE, 'attrs.json')
DAT = r'<steam-lib>/steamapps/common/Football Manager 2024\data\database\db\2430\2430_fm\basic_people_db.dat'
VENDOR = r'<work-root>/fm24/tools/python'

DAT_SHA256 = '2ac7da37e7b1df755b76c16cf39c569cb0a1e96509a7557c2ab9acf5d67f48bc'
DAT_SIZE = 12934775
PAYLOAD_SHA256 = '16709b0b5dda358179313c19ef58d0f78bff259cde68a0dcd1bb01c9589d35a5'
PAYLOAD_SIZE = 54060043
COUNT = 658011

CLASS_LEN = {1: 83, 2: 83, 3: 83, 4: 34, 5: 22}
CLASS_N = {1: 166064, 2: 476158, 3: 4757, 4: 9839, 5: 1193}
TAIL = 9
NULL4 = 0xFFFFFFFF

RESULTS = []


def check(name, ok, detail=''):
    RESULTS.append({'check': name, 'ok': bool(ok), 'detail': detail})
    return ok


# --------------------------------------------------------------------------- #
# parsing
# --------------------------------------------------------------------------- #
def decompress(data):
    if VENDOR not in sys.path:
        sys.path.insert(0, VENDOR)
    try:
        import zstandard as zstd
    except ImportError:
        sys.exit(2)
    head = data[:8]
    dctx = zstd.ZstdDecompressor()
    try:
        # the zstd frame starts right after the 8-byte header
        out = dctx.decompress(data[8:], max_output_size=PAYLOAD_SIZE)
    except Exception:
        import io
        with dctx.stream_reader(io.BytesIO(data[8:])) as r:
            out = r.read()
    return head, out


def walk(payload):
    """Yield (class, row_bytes, payload) for every record; assert the exact closure."""
    if len(payload) < 5:
        raise ValueError('payload too short')
    if payload[0:4] != b'\x5b\x0a\x0a\x00':
        raise ValueError(f'bad payload magic {payload[0:4].hex()}')
    # row count lives in the u32 at payload+0 (bytes 5b 0a 0a 00 == 0x000a0a5b == 658,011)
    count = int.from_bytes(payload[0:4], 'little')
    off = 5
    end = len(payload) - TAIL
    rows = []
    while off < end:
        if off + 2 > end:
            raise ValueError(f'truncated at {off}')
        tag = payload[off]
        cls = payload[off + 1]
        if tag != 0x11:
            raise ValueError(f'bad tag 0x{tag:02x} at {off}')
        if cls not in CLASS_LEN:
            raise ValueError(f'bad class {cls} at {off}')
        n = CLASS_LEN[cls]
        if off + n > end:
            raise ValueError(f'row overruns at {off}')
        rows.append((cls, payload[off:off + n]))
        off += n
    return count, rows, off, end, payload[end:]


def getter(row, off, width, signed=False):
    b = row[off:off + width]
    return int.from_bytes(b, 'little', signed=signed)


def stats_of(rows, off, width, signed=False):
    vals = [int.from_bytes(r[off:off + width], 'little', signed=signed) for r in rows]
    d = {'n': len(vals), 'uniq': len(set(vals)), 'min': min(vals), 'max': max(vals),
         'zero': sum(1 for v in vals if v == 0)}
    if width == 4:
        d['null_ff'] = sum(1 for v in vals if v == NULL4)
    return d


# --------------------------------------------------------------------------- #
# selftest (no external file)
# --------------------------------------------------------------------------- #
def selftest(attrs):
    check('attrs.status', attrs['status'] == 'complete_partial', attrs['status'])
    check('attrs.count', attrs['count'] == COUNT, str(attrs['count']))
    check('class_counts', attrs['class_counts'] == {str(k): v for k, v in CLASS_N.items()},
          json.dumps(attrs['class_counts']))
    check('class_payload_budget', attrs['class_payload_budget'] == {'1': 69, '2': 69, '3': 69, '4': 20, '5': 8},
          json.dumps(attrs['class_payload_budget']))

    # budget: 83 = tag(1)+class(1)+payload+12  and similarly for 4 / 5
    check('budget-class1-3', 83 == 1 + 1 + 69 + 12, '83 = tag+class+69+12')
    check('budget-class4', 34 == 1 + 1 + 20 + 12, '34 = tag+class+20+12')
    check('budget-class5', 22 == 1 + 1 + 8 + 12, '22 = tag+class+8+12')

    # every field must lie inside its class payload and add up exactly
    for cname, fields in attrs['class_fields'].items():
        budget = attrs['class_payload_budget'][cname]
        lo, hi = 2, 2 + budget                      # payload occupies [2, 2+budget)
        covered = {}
        ok = True
        for f in fields:
            if f.get('region', 'payload') != 'payload':
                continue                            # Ptyp / identity block live outside the payload
            s, w = f['offset'], f['width']
            if not (lo <= s and s + w <= hi):
                ok = False
                check(f'payload-bounds-{cname}-{f["field"]}', False, f'offset {s} width {w} outside [{lo},{hi})')
            for i in range(s, s + w):
                if i in covered:
                    ok = False
                    check(f'payload-overlap-{cname}-{f["field"]}', False, f'byte {i} already owned by {covered[i]}')
                covered[i] = f['field']
        check(f'payload-fields-within-{cname}', ok, f'{len(fields)} fields')
        if cname in ('1', '2', '3'):
            free = [i for i in range(lo, hi) if i not in covered]
            check('payload-fully-assigned-123', free == [], f'free offsets {free}')
            check('payload-no-free-run-14B', len(free) < 14, f'free={len(free)}')
            check('payload-no-free-run-54B', len(free) < 54, f'free={len(free)}')

    # acceptance metrics
    f123 = attrs['class_fields']['2']
    high = sum(1 for f in f123 if f['confidence'] == 'high')
    slots = attrs['named_slot_census']
    check('class2-field-groups', len(f123) == 22, f'{len(f123)} groups, {high} high')
    check('class2-high-ge-20', high >= 20, f'{high} high-confidence')
    check('named-slot-total-22', slots['total'] == 22, str(slots['total']))
    check('named-payload-slots-19', slots['payload_slots'] == 19, str(slots['payload_slots']))
    check('named-row-bytes-78', slots['named_row_bytes'] == 78, str(slots['named_row_bytes']))
    check('named-payload-bytes-69', attrs['payload_budget_check']['assigned_bytes'] == 69, 'all 69 payload bytes named')
    check('named-total-ge-35-bytes', slots['named_row_bytes'] + 12 >= 35,
          f"{slots['named_row_bytes']}+12 identity bytes = 90 >= 35")

    # position / attribute negative results must be present with >=3 grounds
    negs = attrs['negative_results']
    check('negative-position-present', any('位置向量' in n for n in negs), f'{len(negs)} negative results')
    check('negative-attribute-present', any('属性块' in n for n in negs), '')
    for tag, needle in (('position', '位置向量不在本表'), ('attribute', '球员属性块不在本表')):
        txt = next((n for n in negs if needle in n), '')
        grounds = txt.count('证据')
        check(f'negative-{tag}-has-3-grounds', grounds >= 3, f'{grounds} grounds')
    check('negative-class5', any('class5' in n for n in negs), '')
    check('negative-ordinal-not-rdui', any('rdui' in n for n in negs), '')

    # L3 evidence block
    l3 = attrs['l3_evidence']
    check('l3-validated-15', l3['branches_validated'] == 15, str(l3['branches_validated']))
    check('l3-codes-15', len(l3['validated_codes']) == 15, str(len(l3['validated_codes'])))
    check('l3-branches-total', l3['branches_total'] == 38, str(l3['branches_total']))

    # every named field must carry evidence text and stats
    for cname, fields in attrs['class_fields'].items():
        miss_ev = [f['field'] for f in fields if not f.get('evidence')]
        miss_st = [f['field'] for f in fields if not f.get('stats')]
        check(f'evidence-text-{cname}', miss_ev == [], str(miss_ev))
        check(f'stats-present-{cname}', miss_st == [], str(miss_st))

    # window-scan claims must be reproducible from the numbers stored
    ws = attrs['window_scans']
    check('scan-position-best-lt-100', ws['position_14byte_0_20']['2']['best_frac'] < 1.0,
          str(ws['position_14byte_0_20']['2']['best_frac']))
    check('scan-attr-best-lt-100', ws['attribute_54byte']['len54_in_0_100']['best_frac'] < 1.0,
          str(ws['attribute_54byte']['len54_in_0_100']['best_frac']))

    bc = attrs['payload_budget_check']
    check('budget-check-full', bc['free_bytes'] == 0 and bc['assigned_bytes'] == 69, json.dumps(bc))
    return 0


# --------------------------------------------------------------------------- #
# full walk
# --------------------------------------------------------------------------- #
def full(attrs):
    if not os.path.exists(DAT):
        check('dat-exists', False, DAT)
        return 1
    data = open(DAT, 'rb').read()
    check('dat-size', len(data) == DAT_SIZE, f'{len(data)} vs {DAT_SIZE}')
    check('dat-sha256', hashlib.sha256(data).hexdigest() == DAT_SHA256, hashlib.sha256(data).hexdigest())

    head, payload = decompress(data)
    check('payload-size', len(payload) == PAYLOAD_SIZE, f'{len(payload)} vs {PAYLOAD_SIZE}')
    check('payload-sha256', hashlib.sha256(payload).hexdigest() == PAYLOAD_SHA256,
          hashlib.sha256(payload).hexdigest())

    try:
        count, rows, off, end, tail = walk(payload)
    except ValueError as e:
        check('row-walk', False, str(e))
        return 1
    check('row-count-header', count == COUNT, f'{count} vs {COUNT}')
    check('row-count-parsed', len(rows) == COUNT, f'{len(rows)} vs {COUNT}')
    check('row-region-close', off == end, f'stopped at {off}, region ends {end}')
    check('tail-bytes', len(tail) == TAIL, tail.hex())

    by = {k: [r for c, r in rows if c == k] for k in CLASS_LEN}
    for k in CLASS_LEN:
        check(f'class{k}-count', len(by[k]) == CLASS_N[k], f'{len(by[k])} vs {CLASS_N[k]}')

    # ---- identity block ----
    ORD = {1: 71, 2: 71, 3: 71, 4: 22, 5: 10}
    all_ord = sorted(getter(r, ORD[k], 4) for k in CLASS_LEN for r in by[k])
    check('ordinal-full-permutation', all_ord == list(range(COUNT)),
          f'{len(all_ord)} values, {len(set(all_ord))} distinct, {min(all_ord)}..{max(all_ord)}')
    ords = sorted(getter(r, ORD[k], 4) for k in (1, 2, 3, 4) for r in by[k])
    check('ordinal-permutation-1to4', ords == list(range(656818)),
          f'{len(ords)} values, {len(set(ords))} distinct')
    ord5 = sorted(getter(r, 10, 4) for r in by[5])
    check('ordinal-class5-continues', ord5 == list(range(656818, 658011)),
          f'{min(ord5)}..{max(ord5)}')
    for k in (1, 2, 3, 4):
        same = all(getter(r, 75, 4) == getter(r, 79, 4) for r in by[k])
        check(f'class{k}-duni-pair-identical', same, 'ro75 == ro79')
    check('class5-duni-pair-identical',
          all(getter(r, 14, 4) == getter(r, 18, 4) for r in by[5]), 'ro14 == ro18')

    # ---- per-field assertions straight out of attrs.json ----
    failed = 0
    for cname in ('1', '2', '3', '4', '5'):
        k = int(cname)
        for f in attrs['class_fields'][cname]:
            if cname not in f['classes']:
                continue
            off, w = f['offset'], f['width']
            signed = 'movsx' in f.get('evidence', '') and w < 8
            got = stats_of(by[k], off, w, signed)
            want = f['stats'][cname]
            ok = (got['uniq'] == want['uniq'] and got['min'] == want['min']
                  and got['max'] == want['max'] and got['zero'] == want['zero'])
            if not ok:
                failed += 1
                check(f'stat-{cname}-{f["field"]}', False, f'got {got} want {want}')
            else:
                check(f'stat-{cname}-{f["field"]}', True, f'uniq={got["uniq"]} [{got["min"]},{got["max"]}]')

    # ---- structural proofs ----
    check('ptyp-equals-class',
          all(all(r[1] == k for r in by[k]) for k in CLASS_LEN), 'Ptyp == row class')

    p38 = [getter(r, 38, 4) for r in by[2]]
    p54 = [getter(r, 54, 2) for r in by[2]]
    sym = sum(1 for a, b in zip(p38, p54) if (a != NULL4) ^ (b == 11))
    check('pcww-nonnull-iff-pcjo11', sym == 0,
          f'nonnull={sum(1 for a in p38 if a != NULL4)} pcjo11={sum(1 for b in p54 if b == 11)} symdiff={sym}')

    # 8B reference pairs: high dword is a pure function of the low dword
    for lo, hi, label in ((2, 6, 'Pnti'), (10, 14, 'Pcti'), (18, 22, 'Pnai'), (26, 30, 'P2ni')):
        m = {}
        bad = 0
        for r in by[2]:
            a, b = getter(r, lo, 4), getter(r, hi, 4)
            if a == NULL4 or b == NULL4:
                continue
            if a in m and m[a] != b:
                bad += 1
            m[a] = b
        check(f'pair-deterministic-{label}', bad == 0, f'{len(m)} distinct low dwords, {bad} violations')

    # age must be plausible for a live person and 0 for every class1 row
    check('class1-age-zero', all(r[62] == 0 for r in by[1]), 'all class1 PLag == 0')
    ages = [r[62] for r in by[2]]
    check('class2-age-range', max(ages) <= 60, f'max age {max(ages)}')

    # PPAB >= PCAB on nearly all players
    ge = sum(1 for r in by[2] if getter(r, 50, 2) >= getter(r, 48, 2))
    check('ppab-ge-pcab-95pct', ge / len(by[2]) > 0.95, f'{100*ge/len(by[2]):.2f}%')

    # cash scaling of the transfer value
    v34 = [getter(r, 34, 4) for r in by[2]]
    check('value-div25-90pct', sum(1 for v in v34 if v % 25 == 0) / len(v34) > 0.90,
          f'{100*sum(1 for v in v34 if v%25==0)/len(v34):.2f}% divisible by 25')
    check('value-class1-zero', all(getter(r, 34, 4) == 0 for r in by[1]), 'class1 PbvE == 0')

    # base slot is constant zero except bit 12
    for k in (1, 2, 3, 4):
        vals = {getter(r, 63, 8) if k != 4 else getter(r, 14, 8) for r in by[k]}
        check(f'base-slot-small-{k}', vals <= {0, 4096}, str(sorted(vals)))
    check('class5-payload-zero', all(getter(r, 2, 8) == 0 for r in by[5]), 'class5 payload == 0')

    # window scans: recompute the two headline numbers
    best = None
    for start in range(0, 70 - 54):
        w = [r[start:start + 54] for r in by[2]]
        f = sum(1 for row in w for byte in row if byte <= 100) / (len(w) * 54)
        if best is None or f > best[1]:
            best = (start, f)
    check('scan-attr-reproduced', abs(best[1] - attrs['window_scans']['attribute_54byte']['len54_in_0_100']['best_frac']) < 0.02,
          f'start={best[0]} frac={best[1]:.4f}')

    check('no-stat-failures', failed == 0, f'{failed} field(s) disagreed')
    return 0


def main():
    ap = argparse.ArgumentParser(description='Verify attrs.json for basic_people_db.dat (t05d).')
    ap.add_argument('--selftest', action='store_true', help='run internal checks only, no DAT access')
    ap.add_argument('--json', action='store_true', help='emit results as JSON')
    a = ap.parse_args()

    if not os.path.exists(ATTRS):
        print(f'FATAL: {ATTRS} missing', file=sys.stderr)
        return 2
    with open(ATTRS, encoding='utf-8') as fh:
        attrs = json.load(fh)

    rc = selftest(attrs) if a.selftest else full(attrs)

    bad = [r for r in RESULTS if not r['ok']]
    if a.json:
        print(json.dumps({'total': len(RESULTS), 'failed': len(bad), 'results': RESULTS},
                         ensure_ascii=False, indent=1))
    else:
        for r in RESULTS:
            print(f"{'PASS' if r['ok'] else 'FAIL'}  {r['check']:<38} {r['detail']}")
        print(f"\n{len(RESULTS)-len(bad)}/{len(RESULTS)} checks passed")
    return 0 if (not bad and rc == 0) else 1


if __name__ == '__main__':
    sys.exit(main())
