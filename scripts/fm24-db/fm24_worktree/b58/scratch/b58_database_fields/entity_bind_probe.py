"""Probe: bind table_N -> entity using official XML database_table_type + field FourCC."""
import json, re, struct, sys, collections
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
MASTER = Path(r'<work-root>/fm24/reports/editor_schema/master.json')
XML = Path(r'<work-root>/fm24_worktree/b56/scratch/b56_cua/b56-invitation-v2-input-1352.xml')

def fourcc(n):
    try: b = struct.pack('>I', int(n))
    except Exception: return None
    return ''.join(chr(x) if 32 <= x < 127 else '.' for x in b)

m = json.loads(MASTER.read_text(encoding='utf-8'))
codes = m['field_codes']
text = XML.read_text(encoding='utf-8', errors='replace')
pat = re.compile(r'id="database_table_type" value="(\d+)"(.{0,4000}?)id="property" value="(\d+)"', re.S)

votes = collections.defaultdict(lambda: collections.Counter())
for g in pat.finditer(text):
    tab, four = g.group(1), fourcc(g.group(3))
    if not four or four not in codes: continue
    locs = codes[four].get('locations') or []
    for loc in locs:
        fname = loc.split('/')[-1].split('#')[0]
        votes[tab][fname] += 1

print('table -> entity vote (from field_codes locations)')
for tab in sorted(votes, key=lambda x: int(x)):
    v = votes[tab]
    total = sum(v.values())
    top = v.most_common(3)
    print(f'  t{tab:<3} total={total:<6} top={[(n, round(c/total*100,1)) for n,c in top]}')
