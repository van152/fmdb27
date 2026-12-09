"""T24C: find the numeric training-weight table.

Strategy (shape + range double constraint, not candidate enumeration):
 1. Load the already-decrypted plaintext blobs (no re-decompression).
 2. Slide a window over every 4-byte-aligned offset looking for runs of f32
    that are all finite, all inside a plausible weight range, non-constant,
    with variance above a floor.
 3. Keep only runs whose length is one of the "expected shapes":
    59 (sessions), 6 (categories), 51/54 (attributes), 6x51, 59x51, 59x6,
    or 62 (plugin session ids).
 4. Report row sums for normalisation checks.

Also scans the plugin image's read-only data for the same shapes, because the
growth math lives in C++ and its constants would be compiled in.
"""
from __future__ import annotations

import argparse
import json
import math
import struct
import sys
from pathlib import Path

REPO = Path('<fm27game>')
PLAIN = REPO / 'runtime' / 'db'
PLUGIN = Path('<game-root>/Football Manager 27 v27.0.1/fm_Data/Plugins/x86_64/game_plugin.dll')

SHAPES = (6, 51, 54, 59, 62, 306, 318, 354, 3009, 59 * 6)

RANGES = (
    ('weight01', 0.0, 5.0),
    ('pct100', 0.0, 100.0),
)


def f32_runs(buf: bytes, lo: float, hi: float, min_len: int):
    """Yield (offset, count) of maximal runs of f32 in [lo,hi], aligned by 4."""
    n = len(buf)
    # unpack in bulk for speed
    count = n // 4
    vals = struct.unpack_from('<%df' % count, buf, 0)
    i = 0
    while i < count:
        v = vals[i]
        if v == v and lo <= v <= hi:
            j = i
            while j < count:
                w = vals[j]
                if not (w == w and lo <= w <= hi):
                    break
                j += 1
            if j - i >= min_len:
                yield i * 4, j - i, vals[i:j]
            i = j
        else:
            i += 1


def stats(run):
    m = sum(run) / len(run)
    var = sum((x - m) ** 2 for x in run) / len(run)
    return m, var, min(run), max(run)


def is_informative(run):
    """Reject constant-ish runs without assuming an absolute scale.

    Normalised weights are ~1/51 so an absolute variance floor would drop the
    very table we are looking for; require relative spread plus value variety.
    """
    m, var, mn, mx = stats(run)
    if len(set(round(x, 6) for x in run)) < 8:
        return False
    if mx <= 0:
        return False
    if (mx - mn) <= 0.01 * mx:
        return False
    if m and math.sqrt(var) / abs(m) <= 0.01:
        return False
    return True


def scan_buffer(name, buf, min_len=40):
    hits = []
    for tag, lo, hi in RANGES:
        for off, cnt, run in f32_runs(buf, lo, hi, min_len):
            if not is_informative(run):
                continue
            m, var, mn, mx = stats(run)
            hits.append({
                'buffer': name, 'offset': off, 'count': cnt, 'range': tag,
                'mean': round(m, 6), 'var': round(var, 6),
                'min': round(mn, 6), 'max': round(mx, 6),
                'shape_hit': cnt in SHAPES,
                'preview': [round(x, 4) for x in run[:24]],
            })
    return hits


def row_sums(run, width):
    rows = []
    for r in range(0, len(run) - width + 1, width):
        rows.append(round(sum(run[r:r + width]), 6))
    return rows


def selftest():
    # synthetic: 6x51 normalised rows must be detected at a known offset
    import random
    random.seed(7)
    mat = [[random.uniform(0.0, 1.0) for _ in range(51)] for _ in range(6)]
    mat = [[v / sum(row) for v in row] for row in mat]
    blob = b'\xaa' * 16 + b''.join(struct.pack('<f', v) for row in mat for v in row)
    hits = scan_buffer('synthetic', blob, min_len=40)
    ok = any(h['offset'] == 16 and h['count'] == 306 for h in hits)
    print('synthetic hits', len(hits), 'exact 6x51 @16:', ok)
    # a constant run must be rejected
    blob2 = struct.pack('<f', 1.0) * 200
    print('constant rejected:', not scan_buffer('const', blob2, min_len=40))
    # a run of NaN/huge must be rejected
    blob3 = struct.pack('<f', 1e30) * 200
    print('huge rejected:', not scan_buffer('huge', blob3, min_len=40))
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--selftest', action='store_true')
    ap.add_argument('--min-len', type=int, default=40)
    ap.add_argument('--out', default=str(REPO / 'tracks/t24c_weight_tables/out/raw_f32_scan.json'))
    args = ap.parse_args()
    if args.selftest:
        raise SystemExit(selftest())

    results = {}
    for p in sorted(PLAIN.glob('*.plain')):
        buf = p.read_bytes()
        hits = scan_buffer(p.name, buf, args.min_len)
        results[p.name] = hits
        print('%-24s %12d bytes  %6d runs  %4d shape hits' % (
            p.name, len(buf), len(hits), sum(1 for h in hits if h['shape_hit'])))

    if PLUGIN.exists():
        buf = PLUGIN.read_bytes()
        hits = scan_buffer(PLUGIN.name, buf, args.min_len)
        results[PLUGIN.name] = hits
        print('%-24s %12d bytes  %6d runs  %4d shape hits' % (
            PLUGIN.name, len(buf), len(hits), sum(1 for h in hits if h['shape_hit'])))

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(results, indent=1))
    print('wrote', out)


if __name__ == '__main__':
    main()
