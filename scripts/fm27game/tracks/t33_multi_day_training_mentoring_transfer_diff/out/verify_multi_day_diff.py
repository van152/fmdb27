#!/usr/bin/env python3
"""Recompute T0 to observed d312 descriptive differences from broker captures.
No live process access. Nonzero exit means the requested experiment is incomplete.
"""
import json
import struct
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def describe(deltas):
    counts = Counter(deltas)
    return {'n': len(deltas), 'unchanged': counts[0],
            'increased': sum(v for k, v in counts.items() if k > 0),
            'decreased': sum(v for k, v in counts.items() if k < 0),
            'min_delta': min(deltas) if deltas else None,
            'max_delta': max(deltas) if deltas else None,
            'sum_delta': sum(deltas),
            'distribution': {str(k): v for k, v in sorted(counts.items())}}


def main():
    a, b = ROOT / 'T0', ROOT / 'T0_full'
    ma, mb = load(a / 'meta.json'), load(b / 'meta.json')
    ra, rb = load(a / 'players_sample.json'), load(b / 'players_sample.json')
    ba, bb = (a / 'players_sample.bin').read_bytes(), (b / 'players_sample.bin').read_bytes()
    # Pointer + UID + vtable guard against index reorder and obvious reuse; not a proof of identity.
    def key(r):
        return (r['ptr'], r['uid'], r['vt_rva'], r['shift'])
    ca, cb = Counter(map(key, ra)), Counter(map(key, rb))
    lookup = {key(r): r for r in rb if cb[key(r)] == 1}
    pairs = [(r, lookup[key(r)]) for r in ra if ca[key(r)] == 1 and key(r) in lookup]
    metrics = {n: [] for n in ('jadedness_i16', 'condition_u16', 'personality_byte_changes', 'ppm_changed')}
    for x, y in pairs:
        shift = x['shift']
        def segment(buf, r, off, n):
            start = r['bin_offset'] + shift + off
            if shift + off + n > r['bin_size'] or start + n > len(buf):
                return None
            return buf[start:start+n]
        for name, off, fmt in [('jadedness_i16', 0x25a, '<h'), ('condition_u16', 0x25c, '<H')]:
            old, new = segment(ba, x, off, 2), segment(bb, y, off, 2)
            if old is not None and new is not None:
                metrics[name].append(struct.unpack(fmt, new)[0] - struct.unpack(fmt, old)[0])
        old, new = segment(ba, x, 0x2f8, 8), segment(bb, y, 0x2f8, 8)
        if old is not None and new is not None:
            metrics['personality_byte_changes'].append(sum(i != j for i, j in zip(old, new)))
        old, new = segment(ba, x, 0x348, 8), segment(bb, y, 0x348, 8)
        if old is not None and new is not None:
            metrics['ppm_changed'].append(int(old != new))
    pa, pb = load(a / 'pools_live.json'), load(b / 'pools_live.json')
    changes = [{'name': k, 'before': pa[k]['used'], 'after': pb[k]['used'],
                'delta': pb[k]['used'] - pa[k]['used']}
               for k in sorted(pa.keys() & pb.keys()) if pa[k]['used'] != pb[k]['used']]
    dynamic = {'from': 'T0', 'to': 'T0_full', 'elapsed_calendar_days_assuming_same_game_timeline': 7,
               'origin_of_date_advance': 'unknown; no CUA action performed in this session',
               'baseline_sample': len(ra), 'after_full_records': len(rb), 'matched_unique_pointer_uid_vtable_shift': len(pairs),
               'measures': {k: describe(v) for k, v in metrics.items()}, 'pool_used_changes': changes}
    checks = []
    def check(name, ok, detail):
        checks.append({'name': name, 'passed': bool(ok), 'detail': detail})
    check('same_pid_and_module', ma['pid'] == mb['pid'] and ma['module_base'] == mb['module_base'], 'Necessary, not sufficient, for same timeline')
    check('observed_dates', ma['current_date_str'] == '2027-d305' and mb['current_date_str'] == '2027-d312', 'd305 -> d312')
    check('full_entity_coverage', mb.get('players_sampled') == mb['arrays']['players']['count'] and mb.get('clubs_sampled') == mb['arrays']['clubs']['count'], f"players={mb.get('players_sampled')}, clubs={mb.get('clubs_sampled')}")
    check('unique_baseline_pairs', len(pairs) == len(ra) and len(ra) > 0, f'{len(pairs)}/{len(ra)} matched')
    check('requested_30_day_samples', False, 'T+15 and T+30 not captured; date advance uncontrolled')
    check('requested_semantic_data', False, 'no decoded CA float/progress records, mentoring pairs, injury days, offer/loan histories')
    passed = sum(c['passed'] for c in checks)
    result = {'all_pass': all(c['passed'] for c in checks), 'checks': checks,
              'summary': {'total': len(checks), 'passed': passed, 'failed': len(checks)-passed}}
    catalog = {'track': 'T33-02', 'status': 'incomplete_dynamic_run',
               'capture_method': 'scripts/t25_live_broker.py read-only snapshots',
               'snapshots': [{'tag': 'T0', 'relative_path': 'T0', 'metadata': ma},
                             {'tag': 'T0_repeat', 'relative_path': 'T0_repeat', 'metadata': load(ROOT / 'T0_repeat' / 'meta.json')},
                             {'tag': 'T0_full', 'relative_path': 'T0_full', 'metadata': mb}],
               'observed_diff': dynamic,
               'limitations': ['Same PID/base does not prove uninterrupted save timeline.',
                   'No controlled in-game date advance; external cause of d305 to d312 unknown.',
                   'T0 is 500-player sample; T0_full is a full entity array capture, not a full-memory dump.',
                   'Snapshot is not atomic; d312 was reconfirmed immediately after capture.',
                   'Player-coach shift is applied based on broker classification; no independent field validation.',
                   'Pool used counts are not event counts; offsets are candidate raw fields, not proven causal training/mentoring outcomes.',
                   'No T+15/T+30 or daily observations; no CA float, actual injury days or transfer state histories.'],
               'safety': {'memory_access': 'broker read-only', 'agent_used_debugger': False,
                          'agent_wrote_process_memory': False, 'agent_saved_or_overwrote_save': False}}
    (ROOT / 'multi_day_diff_catalog.json').write_text(json.dumps(catalog, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')
    (ROOT / 'verify_result.json').write_text(json.dumps(result, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result['all_pass'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
