"""Development-only single-row editor.exe oracle at a grammar-computed offset."""
import argparse
import sys

import fm27_config as cfg
from w1_01_unicorn_master import EditorEmulator, Image, CTX, Fault, trace
from w2_01_fm27_reader import FM27Archive


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('arch',choices=('server','client'))
    p.add_argument('tid',type=int)
    p.add_argument('ordinal',type=int)
    p.add_argument('offset',type=int)
    p.add_argument('--selftest',action='store_true')
    a = p.parse_args()
    try:
        archive = FM27Archive(a.arch)
        b = archive.payload(a.tid)
        emu = EditorEmulator(Image())
        pair = archive._raw[8:12]
        emu.mu.mem_write(CTX+0x720,pair)
        emu.mu.mem_write(0x1420CDBDA,pair[2:]+pair[:2])
        if a.selftest:
            return int(trace(emu,a.arch,a.tid,b,probe=True)['status']=='held')
        emu.stream_flags = 2 if a.tid in (0,72) else 0
        emu.mu.mem_write(0x1420CDC0A,bytes([bool(emu.stream_flags)]))
        emu.payload,emu.pos,emu.end = b,a.offset+1,len(b)-9
        emu.row(a.tid,b[a.offset],int(a.arch=='server'),a.ordinal,17)
        print(f'{a.offset=} flag={b[a.offset]} reader={emu.last_slot:x} end={emu.pos}')
        for r in emu.reads:
            print(r['wire_pos']-a.offset,r['caller'],r['n'],r['dst_kind'],r['u_val'])
        return 0
    except Fault as exc:
        print(exc,file=sys.stderr)
        return 1
    except (OSError,ValueError,KeyError) as exc:
        print(exc,file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
