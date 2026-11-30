"""Read representative FM27 COMP/TEAM archive rows to inspect wire values."""
from __future__ import annotations

import fm27_config as cfg
import w2_01_fm27_reader as wire
import w3_03_named_export as old


def main():
    for arch,tid,wanted in [('server',25,{11,67,130931}), ('client',25,{11,67,130931}),
                            ('server',24,{602,680,110}), ('server',3,{602,680}),
                            ('server',9,{110}), ('server',10,{110})]:
        a = wire.FM27Archive(arch)
        b = a.payload(tid)
        spec = old.grammar(arch,tid)
        for row in wire._walk(a,tid,b,{},False,True):
            if row['uid'] not in wanted:
                continue
            cols = [(p,o,v) for p,o,_,_,v in old.read_columns(spec[row['flag']],row['flag'],b,row)]
            if tid == 25:
                cols = [(p,o,v) for p,o,v in cols if p.count('/') < 3 or p.startswith('0/39')]
            elif tid != 24:
                cols = [(p,o,v) for p,o,v in cols if p in {'0/6', '0/61'}]
            print(arch,tid,row['uid'],row['ordinal'],row['flag'],cols)


if __name__ == '__main__':
    main()
