from pathlib import Path

p = Path('lib/db_evolution.py')
s = p.read_bytes()
fixed = s.replace(b'\x00', b'\\x00')
p.write_bytes(fixed)
print('nulls before', s.count(b'\x00'), 'after', fixed.count(b'\x00'))
