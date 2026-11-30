"""Print compact development diagnostics for W1 wire traces."""
import argparse
import json
from itertools import groupby

import fm27_config as cfg


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('arch',choices=('server','client'))
    p.add_argument('tid',type=int)
    p.add_argument('rows',type=int,nargs='*')
    p.add_argument('--selftest',action='store_true')
    a = p.parse_args()
    ts = json.loads((cfg.SCRATCH_DIR / 'w1_01_unicorn' / 'out' / 'wire_traces_79of79.json').read_bytes())['tables']
    t = next((t for t in ts if t['archive']==a.arch and t['table_id']==a.tid),None)
    if t is None:
        return 2
    if a.selftest:
        return int(any(sum(x['n'] for x in r['reads']) != r['row_len']+int(t['reader_slot']==19) for r in t['wire_traces']))
    for i in a.rows or [0]:
        r = t['wire_traces'][i]
        print(f"ROW {i} flag={r['flag']} start={r['row_start']} reader={r['reader_va']:x}")
        for _, rr in groupby(r['reads'],lambda x:int(x['caller'],16)//256):
            print(' '.join(f"{x['caller'][5:]}:{x['n']}{x['dst_kind'][4:] if x['dst_kind'].startswith('str_') else ''}={x['u_val']}" for x in rr))
    return 0


if __name__=='__main__':
    raise SystemExit(main())
