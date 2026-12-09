"""独立探索 basic_people.plain 记录宽度（T24E 思路，不看 T24A 代码）。"""
import struct, collections, json, sys

DATA = '<fm27game>/runtime/db/basic_people.plain'
MARKER = 0x11
MAX_W = 400
K_CHAIN = 5  # 连续命中最多检查 K 个后续位置


def load():
    with open(DATA, 'rb') as f:
        return f.read()


def discover_width(data, off):
    """从 off 处记录起始，搜索下一个 0x11 作为下一条记录起点；
    返回 (next_off, width, score)。"""
    limit = min(off + MAX_W + 1, len(data))
    cands = [x for x in range(off + 2, limit) if data[x] == MARKER]
    if not cands:
        return None, None, 0
    best = None
    bestscore = -1
    for x in cands:
        W = x - off
        if W <= 0:
            continue
        score = 0
        pos = off
        for _ in range(K_CHAIN):
            pos += W
            if pos < len(data) and data[pos] == MARKER:
                score += 1
            else:
                break
        if score > bestscore:
            bestscore = score
            best = (x, W)
    if best is None:
        return None, None, 0
    return best[0], best[1], bestscore


def main():
    data = load()
    row_count = struct.unpack_from('<I', data, 0)[0]
    print('file_size', len(data), 'header_row_count', row_count, 'reserved', data[4])

    off = 5
    n = 0
    ptype_counter = collections.Counter()
    width_by_ptype = collections.defaultdict(collections.Counter)
    ca_vals = []
    pa_vals = []
    ordinals = []
    first_bad = None
    last_off = 5
    chain = []  # (off, ptype, width)

    while off + 2 <= len(data):
        marker = data[off]
        if marker != MARKER:
            if first_bad is None:
                first_bad = (n, off, marker)
            # 尝试向后找下一个 marker 同步
            nxt = data.find(b'\x11', off + 1)
            if nxt == -1 or nxt > off + MAX_W:
                break
            off = nxt
            continue
        ptype = data[off + 1]
        # 剩余字节不足最小已知记录宽度(68)，视为文件尾截断记录，停止
        if off + 84 > len(data):
            # 最后一条不完整/短记录，记录后停止
            if first_bad is None:
                first_bad = ('short_tail', n, off, len(data) - off, ptype)
            break
        next_off, width, score = discover_width(data, off)
        if next_off is None:
            break
        ptype_counter[ptype] += 1
        width_by_ptype[ptype][width] += 1
        chain.append((off, ptype, width))
        ca = struct.unpack_from('<H', data, off + 48)[0]
        pa = struct.unpack_from('<H', data, off + 50)[0]
        ordinal = struct.unpack_from('<I', data, off + 72)[0]
        dbid = struct.unpack_from('<I', data, off + 76)[0]
        uid = struct.unpack_from('<I', data, off + 80)[0]
        ca_vals.append(ca)
        pa_vals.append(pa)
        ordinals.append(ordinal)
        last_off = off
        off = next_off
        n += 1
        if n % 200000 == 0:
            print(f'  parsed {n} records, off={off}')

    print('\n=== RESULT ===')
    print('parsed records:', n)
    print('final off:', last_off, 'next off would be:', off, 'file_size:', len(data),
          'tail gap:', len(data) - off)
    print('ptype counts:', dict(ptype_counter))
    print('width by ptype:')
    for p, ctr in sorted(width_by_ptype.items()):
        print(f'  ptype={p}: {dict(ctr)}')
    print('first_bad_marker:', first_bad)
    print('CA min/max:', (min(ca_vals), max(ca_vals)) if ca_vals else None,
          '| PA min/max:', (min(pa_vals), max(pa_vals)) if pa_vals else None)
    print('ordinal first/last:', (ordinals[0], ordinals[-1]) if ordinals else None,
          '| ordinal monotonic:', all(ordinals[i] < ordinals[i+1] for i in range(min(len(ordinals), 100000))) if ordinals else None)
    print('sample first 5:')
    for off, ptype, width in chain[:5]:
        ca = struct.unpack_from('<H', data, off + 48)[0]
        pa = struct.unpack_from('<H', data, off + 50)[0]
        ordinal = struct.unpack_from('<I', data, off + 72)[0]
        dbid = struct.unpack_from('<I', data, off + 76)[0]
        uid = struct.unpack_from('<I', data, off + 80)[0]
        print(f'  off={off} ptype={ptype} W={width} CA={ca} PA={pa} ordinal={ordinal} dbid={dbid} uid={uid}')

    # 写出供 verify 使用的轻量结果
    out = {
        'file_size': len(data),
        'header_row_count': row_count,
        'parsed_records': n,
        'final_off': last_off,
        'tail_gap': len(data) - off,
        'ptype_counts': dict(ptype_counter),
        'width_by_ptype': {str(p): dict(ctr) for p, ctr in width_by_ptype.items()},
        'ca_min': min(ca_vals) if ca_vals else None,
        'ca_max': max(ca_vals) if ca_vals else None,
        'pa_min': min(pa_vals) if pa_vals else None,
        'pa_max': max(pa_vals) if pa_vals else None,
        'ordinal_first': ordinals[0] if ordinals else None,
        'ordinal_last': ordinals[-1] if ordinals else None,
        'first_bad_marker': first_bad,
    }
    with open('tracks/t24e_verify_basic/out/explore_result.json', 'w') as f:
        json.dump(out, f, indent=2)
    print('\nwrote tracks/t24e_verify_basic/out/explore_result.json')


if __name__ == '__main__':
    main()
