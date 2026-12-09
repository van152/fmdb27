#!/usr/bin/env python3
"""Evidence inventory for T33; never accesses the game process."""
import json
from pathlib import Path

OUT = Path(__file__).resolve().parent
PROJECT = OUT.parents[2]


def main():
    catalog = json.loads((OUT / 'live_match_diff_catalog.json').read_text(encoding='utf-8'))
    checks = []

    def check(name, passed, detail):
        checks.append({'name': name, 'passed': bool(passed), 'detail': detail})

    check('catalog_identity', catalog.get('track') == 'T33-01', 'T33-01 catalog')
    for key in ('capture', 'retry_capture'):
        entry = catalog.get(key, {})
        path = PROJECT / entry.get('raw_snapshot_dir', '') / 'meta.json'
        try:
            meta = json.loads(path.read_text(encoding='utf-8'))
            ok = (meta.get('pid') == entry.get('pid') and meta.get('timestamp') == entry.get('timestamp')
                  and meta.get('current_date_str') == entry.get('current_date'))
        except (OSError, ValueError):
            ok = False
        check(key + '_metadata', ok, str(path))
    observations = catalog.get('live_match_observations', [])
    # No schema for match evidence is yet established; never promote arbitrary non-empty
    # claims to verified results. Once evidence exists, add explicit validation against
    # timestamped raw frames, identities, events and independent static references.
    check('match_frame_evidence', False, f'{len(observations)} observations; no validated in-match frame set')
    check('substitution_threshold_evidence', False, 'No validated substitution events or thresholds')
    check('minute_curves_and_halftime_evidence', False, 'No verified 22-player time series')
    check('shout_effect_evidence', False, 'No validated before/after shout event series')
    passed = sum(c['passed'] for c in checks)
    result = {'all_pass': passed == len(checks), 'checks': checks,
              'summary': {'total': len(checks), 'passed': passed, 'failed': len(checks) - passed}}
    (OUT / 'verify_result.json').write_text(json.dumps(result, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result['all_pass'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
