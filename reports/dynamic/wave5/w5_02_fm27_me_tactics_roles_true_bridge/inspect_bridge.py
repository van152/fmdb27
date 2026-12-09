"""Inspect only FM27 game code, business strings and PE metadata. All addresses are RVAs."""
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(next((ROOT / 'wave4').glob('w4_08*'))))
from me_lib import PEImage, xrefs_strict
from capstone import Cs, CS_ARCH_X86, CS_MODE_64

DLL = ROOT / 'bin/game_plugin.dll'

def dump(pe, address, length=None):
    fn = pe.func_at(address)
    a, b = (address, address + length) if length else (fn.begin, fn.end)
    assert 0x1000 <= a < b <= 0x4c36000
    print(f'RVA {a:#x}..{b:#x}, containing {fn}')
    cs = Cs(CS_ARCH_X86, CS_MODE_64)
    for pos, size, op, args in cs.disasm_lite(pe.read(a, b-a), a):
        more = ''
        match = re.search(r'\[rip ([+-]) (0x[0-9a-f]+)\]', args)
        if match:
            target = pos + size + int(match[1] + match[2], 16)
            more = f' -> {target:#x}'
            if 0x4c36000 <= target < 0x57e7f00:
                string = pe.read(target, 150).split(b'\0')[0]
                if string.isascii() and string.isalnum() or re.fullmatch(rb'[ -~]{4,}', string):
                    more += ' ' + string.decode('ascii')
        print(f'{pos:09x}  {op:8} {args}{more}')

if __name__ == '__main__':
    pe = PEImage(str(DLL))
    mode, *params = sys.argv[1:]
    if mode == 'strings':
        start, end = (int(p, 16) for p in params[:2]); assert 0x4c36000 <= start < end <= 0x57e8000
        for m in re.finditer(rb'[ -~]{4,}', pe.read(start, end-start)):
            if len(params) == 2 or re.search(params[2].encode(), m[0], re.I): print(hex(start + m.start()), m[0].decode())
    elif mode == 'refs':
        for target, hits in xrefs_strict(pe, [int(p,16) for p in params], sections=('.xtext',)).items():
            print(hex(target), [(hex(i), hex(pe.func_at(i).begin)) for i in hits])
    elif mode == 'dump':
        for span in params:
            a, *n = span.split('+'); dump(pe, int(a,16), int(n[0],16) if n else None)
    else:
        raise SystemExit('use dump RVA[+LENGTH], refs RVA..., or strings START END [REGEX]')
