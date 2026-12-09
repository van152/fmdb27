import importlib.util
import re
import subprocess
import sys
from pathlib import Path

spec = importlib.util.spec_from_file_location('q', 'work/q.py')
q = importlib.util.module_from_spec(spec)
spec.loader.exec_module(q)
db = q.DB()


def pairs(asm_path):
    lines = Path(asm_path).read_text(encoding='utf-8').split('\n')
    out = []
    cur = None
    for i, ln in enumerate(lines):
        m = re.search(r'; "([^"]+)"', ln)
        if m:
            cur = m.group(1)
            continue
        if cur is None:
            continue
        mm = re.search(r'\bmov (e?[a-z0-9]+),([0-9A-F]+)h$', ln.strip())
        if mm and mm.group(1) not in ('r8d',):
            out.append((cur, int(mm.group(2), 16), mm.group(1)))
            cur = None
            continue
        if re.search(r'\bjmp\b', ln) and 'short' not in ln:
            cur = None
    return out


for fn, label in ((0x016F25A0, 'training_session_registry'), (0x016EF880, 'schedule_template_registry')):
    p = f'work/t21/fn_{fn:08X}.asm'
    if not Path(p).exists():
        subprocess.run([sys.executable, '-B', 'work/q.py', 'dump', f'{fn:08X}', 'quiet'], check=True)
    pr = pairs(p)
    print(f"\n===== {label} 0x{fn:08X}  pairs={len(pr)}")
    for name, v, reg in pr:
        print(f"  {v:>4} 0x{v:02X}  [{reg}]  {name}")