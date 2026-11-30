"""List editor.exe static call sites or disassemble its PE exception ranges."""
import argparse
from bisect import bisect_right
import capstone
import pefile
import fm27_config as cfg


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('va', nargs='*', type=lambda s: int(s, 16))
    ap.add_argument('--selftest', action='store_true')
    ap.add_argument('--calls', action='store_true')
    ap.add_argument('--limit', type=int, default=0)
    args = ap.parse_args()
    p = pefile.PE(str(cfg.EDITOR_EXE))
    base = p.OPTIONAL_HEADER.ImageBase
    funcs = [e.struct for e in p.DIRECTORY_ENTRY_EXCEPTION]
    starts = [e.BeginAddress + base for e in funcs]
    if args.selftest:
        return int(not starts)
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    for a in args.va:
        f = funcs[bisect_right(starts, a)-1]
        print(f'{a:x}: {f.BeginAddress+base:x}..{f.EndAddress+base:x}')
        for i, (va, _, mnem, ops) in enumerate(md.disasm_lite(p.get_data(f.BeginAddress, f.EndAddress-f.BeginAddress), f.BeginAddress+base)):
            if args.limit and i >= args.limit:
                break
            if not args.calls or mnem == 'call':
                print(f'{va:x}: {mnem} {ops}')
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
