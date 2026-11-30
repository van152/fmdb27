"""Extract poly-reader read sequences from the decompiled slot-18 readers.

Produces scratch/ext5_server_extra/poly_readers.json:  tag -> ops, where ops is
a list of ('field', off, size) / ('blob', off) / ('ver_ge', hex, then_ops,
else_ops) / ('raw', size) / ('skip',).  Every op is derived from editor.exe
decompile lines; the JSON records the source VA per reader.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, r'<source repo>\scripts')
import fm27_config as cfg  # noqa: E402

IDA = cfg.SCRATCH_DIR / 'ext5_server_extra' / 'ida'
W3 = cfg.SCRATCH_DIR / 'w3_05_extra_l3' / 'ida'

READ_RE = re.compile(
    r"\)\(\*a2 \+ 40LL\)\)\(\*a2, (a1 \+ (\d+)|&v\d+|v\d+|&Block|Block|p_Block|&v259), (\d+)\)")
READ_RE2 = re.compile(
    r"\)\(\*(?:_QWORD|_DWORD \*)?\*a2 \+ 40LL\)\)\((?:\*a2|v\d+), (a1 \+ (\d+)|&v\d+|v\d+), (\d+)\)")
VER_RE = re.compile(r"WORD4\(xmmword_1420CDBD0\) (>=|<=|>|<) (0x[0-9A-Fa-f]+u?)")
ASSIGN_RE = re.compile(r"\*(?:_DWORD|_WORD|_BYTE|_QWORD) ?\*?\(?(?:a1 \+ (\d+)\)?)? ?= v")
BLOB_RE = re.compile(r"sub_140001A00\(\(_DWORD \*\)\*a2, [^,]+, \(_QWORD \*\)?\(a1 \+ (\d+)\)")


def parse_reader(path):
    """Very small line-oriented extraction. Returns (ops, complete)."""
    text = Path(path).read_text()
    ops = []
    pending_local = None  # (local_name, size) awaiting its assignment
    depth_ver = 0
    for line in text.splitlines():
        line = line.strip()
        m = READ_RE.search(line) or READ_RE2.search(line)
        if m and '40LL' in line:
            target = m.group(1)
            size = int(m.group(m.lastindex))
            if target.startswith('a1 +'):
                off = int(target.split('+')[1].strip())
                ops.append(('field', off, size))
                pending_local = None
            else:
                name = target.lstrip('&')
                pending_local = (name, size)
                ops.append(('local', size))
            continue
        mb = BLOB_RE.search(line)
        if mb:
            ops.append(('blob', int(mb.group(1))))
            continue
        mv = VER_RE.search(line)
        if mv:
            ops.append(('ver_gate', mv.group(2)))
            continue
        # local stored into a1+M right after a local read
        ma = re.match(r"\*\((?:_DWORD|_WORD|_BYTE|_QWORD) ?\*\)\(?a1 \+ (\d+)\)? = v", line)
        if ma and ops and ops[-1][0] == 'local':
            ops[-1] = ('field', int(ma.group(1)), ops[-1][1])
            continue
        ma2 = re.match(r"\*\(?:_DWORD|_WORD|_BYTE\) ?\*\(a1 \+ (\d+)\) = v", line)
        if ma2 and ops and ops[-1][0] == 'local':
            ops[-1] = ('field', int(ma2.group(1)), ops[-1][1])
            continue
    # sanity: any trailing 'local' ops mean untracked targets
    complete = all(op[0] != 'local' for op in ops)
    return ops, complete


def main():
    tagmap = json.loads((IDA / '..' / 'poly_tag_map.json').read_text())
    out = {}
    incomplete = []
    for tag, (cls, reader_hex) in sorted(tagmap.items(), key=lambda kv: int(kv[0])):
        va = reader_hex
        path = IDA / f'{va}.c'
        if not path.exists():
            path = W3 / f'{va}.c'
        if not path.exists():
            incomplete.append((tag, cls, va, 'no decompile'))
            continue
        ops, ok = parse_reader(path)
        out[tag] = dict(cls=cls, va=va, ops=ops)
        if not ok or not ops:
            incomplete.append((tag, cls, va, 'unparsed locals/empty'))
    (IDA / '..' / 'poly_readers.json').write_text(json.dumps(out, indent=1))
    print('extracted:', len(out), 'incomplete:', len(incomplete))
    for t, cls, va, why in incomplete:
        print(f'  tag {t} {cls} {va}: {why}')


if __name__ == '__main__':
    main()
