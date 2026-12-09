import importlib.util
spec = importlib.util.spec_from_file_location('q', 'work/q.py')
q = importlib.util.module_from_spec(spec)
spec.loader.exec_module(q)
db = q.DB()
BT = chr(92)  # backslash
paths = sorted({k.decode('latin1', 'replace') for k in db.sidx
                if b'TeamCity' in k or k.startswith(b'C:' + BT.encode())})
print("full build paths:", len(paths))
for p in paths[:40]:
    print("  ", p)
print()
cpp = sorted({k.decode('latin1', 'replace') for k in db.sidx if k.lower().endswith(b'.cpp')})
print("cpp anchors:", len(cpp))
tr = [c for c in cpp if 'train' in c.lower() or 'player' in c.lower() or 'attribute' in c.lower()]
print("  training/player related:", tr)