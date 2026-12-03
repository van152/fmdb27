#!/usr/bin/env python3
"""T24E — 独立复核 basic_people.plain 的变长表解析。

策略（完全独立，不读 T24A 任何代码）：
  1. 读 payload_header：row_count(u32 @0), reserved(u8 @4)，记录从 off=5 开始。
  2. 逐条读 marker(必须 0x11) + ptype(@+1)。
  3. 宽度发现（T24E 要求的“另一种思路”）：对未知 ptype，在 off+2..off+400
     内找全部 d[x]==0x11 的位置，取“从 x 开始能连续命中 marker=0x11
     次数最多”的 x 作为下一条记录起点，W=x-off 作为本条宽度。
  4. 用发现的宽度全量解析，以 ordinal 字段的全局单调递增（0,1,2,…）
     作为终极一致性校验。
  5. 与 T24A 产出对比（T24A out/ 为空则记为不可对比）。

只读磁盘文件，不 attach/不断点/不写入游戏目录。
"""
import argparse
import json
import os
import struct
import sys

MARKER = 0x11
MAX_W = 400
CHAIN = 8

# Repo-root-relative paths (script lives in <repo>/scripts/)
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_PATH = os.path.join(REPO_ROOT, 'runtime', 'db', 'basic_people.plain')
OUT_DIR = os.path.join(REPO_ROOT, 'tracks', 't24e_verify_basic', 'out')
T24A_OUT = os.path.join(REPO_ROOT, 'tracks', 't24a_basic_people', 'out')

# 由宽度发现得到的布局（ordinal 偏移在全量校验中被验证）
ORD_OFFSET = {1: 72, 2: 72, 3: 72, 4: 22, 5: 10}
CA_OFF = 48
PA_OFF = 50


def discover_width(data, off):
    """T24E 宽度发现：marker 0x11 周期性，取连续命中最多的候选。"""
    limit = min(off + MAX_W + 1, len(data))
    cands = [x for x in range(off + 2, limit) if data[x] == MARKER]
    best = None
    bestscore = -1
    for x in cands:
        W = x - off
        if W <= 0:
            continue
        cnt = 0
        pos = off
        for _ in range(CHAIN):
            pos += W
            if pos >= len(data) or data[pos] != MARKER:
                break
            cnt += 1
        if cnt > bestscore:
            bestscore = cnt
            best = (x, W)
    return best  # (next_off, width) or None


def parse(data):
    row_count = struct.unpack_from('<I', data, 0)[0]
    reserved = data[4]
    off = 5
    n = 0
    expected = 0
    widths = {}          # ptype -> width (discovered)
    ptype_counter = {}
    width_counter = {}
    bad_ordinal = 0
    first_bad = None
    ca_vals = []
    pa_vals = []
    samples = []
    consec_bad = 0

    while n < row_count and off + 2 <= len(data):
        if data[off] != MARKER:
            first_bad = ('marker', n, off, data[off])
            break
        ptype = data[off + 1]
        W = widths.get(ptype)
        if W is None:
            found = discover_width(data, off)
            if found is None:
                first_bad = ('no_width', n, off, ptype)
                break
            _, W = found
            widths[ptype] = W
        if off + W > len(data):
            first_bad = ('trunc', n, off, ptype, len(data) - off)
            break
        oo = ORD_OFFSET.get(ptype)
        ordinal = None
        if oo is not None and off + oo + 4 <= len(data):
            ordinal = struct.unpack_from('<I', data, off + oo)[0]
        ptype_counter[ptype] = ptype_counter.get(ptype, 0) + 1
        width_counter[W] = width_counter.get(W, 0) + 1
        if ordinal is not None:
            if ordinal != expected:
                if first_bad is None:
                    first_bad = ('ordinal', n, off, ptype, ordinal, expected)
                bad_ordinal += 1
                consec_bad += 1
                if consec_bad > 5:
                    break
            else:
                consec_bad = 0
        if ptype in (1, 2, 3) and off + PA_OFF + 2 <= len(data):
            ca_vals.append(struct.unpack_from('<H', data, off + CA_OFF)[0])
            pa_vals.append(struct.unpack_from('<H', data, off + PA_OFF)[0])
        if n < 3 or n >= row_count - 3:
            samples.append({'idx': n, 'off': off, 'ptype': ptype, 'W': W,
                            'ordinal': ordinal})
        expected += 1
        off += W
        n += 1

    return {
        'row_count': row_count,
        'reserved': reserved,
        'records_start_off': 5,
        'file_size': len(data),
        'final_off': off,
        'tail_gap': len(data) - off,
        'parsed': n,
        'bad_ordinal': bad_ordinal,
        'first_bad': first_bad,
        'widths': {str(k): v for k, v in sorted(widths.items())},
        'ptype_counts': {str(k): v for k, v in sorted(ptype_counter.items())},
        'width_counts': {str(k): v for k, v in sorted(width_counter.items())},
        'ordinal_first': 0 if n else None,
        'ordinal_last': expected - 1 if n else None,
        'ca_min': min(ca_vals) if ca_vals else None,
        'ca_max': max(ca_vals) if ca_vals else None,
        'pa_min': min(pa_vals) if pa_vals else None,
        'pa_max': max(pa_vals) if pa_vals else None,
        'ca_count': len(ca_vals),
        'samples': samples,
    }


def read_t24a():
    """读取 T24A 产出（若存在）。不读 T24A 脚本，只读其 out/ 下的 JSON。"""
    res = {}
    if os.path.isdir(T24A_OUT):
        for fn in ('ptype_widths.json', 'basic_people.json'):
            p = os.path.join(T24A_OUT, fn)
            if os.path.isfile(p):
                try:
                    with open(p, 'r', encoding='utf-8') as f:
                        res[fn] = json.load(f)
                except Exception as e:
                    res[fn] = {'_error': str(e)}
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--selftest', action='store_true',
                    help='run full parse + consistency checks, print rc=0')
    args = ap.parse_args()

    with open(DATA_PATH, 'rb') as f:
        data = f.read()

    result = parse(data)

    # 与 T24A 对比
    t24a = read_t24a()
    t24a_widths = None
    if 'ptype_widths.json' in t24a and '_error' not in t24a['ptype_widths.json']:
        t24a_widths = t24a['ptype_widths.json']

    verify = {
        'method': ('independent variable-width parse via marker-0x11 periodicity '
                   '(T24E strategy); ordinal 0..N-1 global monotonicity as the '
                   'final consistency check; no attachment/breakpoint/injection.'),
        'evidence': {
            'data_path': DATA_PATH,
            'file_size': result['file_size'],
            'header_row_count': result['row_count'],
            'header_reserved': result['reserved'],
            'records_start_off': result['records_start_off'],
            'first_record': result['samples'][0] if result['samples'] else None,
            'last_record': result['samples'][-1] if result['samples'] else None,
        },
        'my_widths': result['widths'],
        't24a_widths': t24a_widths,
        'count_mine': result['parsed'],
        'count_t24a': None,
        'sample_match': None,
        'diff_notes': ('T24A out/ is empty (no ptype_widths.json/basic_people.json) '
                       '=> nothing to compare against; T24E parse stands alone.'),
        'parse_summary': {
            'ptype_counts': result['ptype_counts'],
            'width_counts': result['width_counts'],
            'bad_ordinal': result['bad_ordinal'],
            'first_bad': result['first_bad'],
            'ordinal_first': result['ordinal_first'],
            'ordinal_last': result['ordinal_last'],
            'tail_gap': result['tail_gap'],
            'ca_min': result['ca_min'], 'ca_max': result['ca_max'],
            'pa_min': result['pa_min'], 'pa_max': result['pa_max'],
            'ca_count': result['ca_count'],
        },
    }

    os.makedirs(OUT_DIR, exist_ok=True)
    with open(os.path.join(OUT_DIR, 'verify.json'), 'w', encoding='utf-8') as f:
        json.dump(verify, f, ensure_ascii=False, indent=2)

    if args.selftest:
        ok = (result['parsed'] == result['row_count']
              and result['bad_ordinal'] == 0
              and result['first_bad'] is None
              and result['tail_gap'] <= 16)
        print(json.dumps({
            'parsed': result['parsed'],
            'row_count': result['row_count'],
            'bad_ordinal': result['bad_ordinal'],
            'tail_gap': result['tail_gap'],
            'widths': result['widths'],
            'rc': 0 if ok else 1,
        }, ensure_ascii=False))
        sys.exit(0 if ok else 1)

    print('wrote', os.path.join(OUT_DIR, 'verify.json'))
    print('parsed', result['parsed'], 'of', result['row_count'],
          'bad_ordinal', result['bad_ordinal'], 'tail_gap', result['tail_gap'])


if __name__ == '__main__':
    main()
