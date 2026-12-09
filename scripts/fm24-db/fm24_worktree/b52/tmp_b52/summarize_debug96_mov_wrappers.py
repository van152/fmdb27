import json
from collections import Counter
from pathlib import Path
d=json.loads(Path('reports/editor_gen/b52_evidence/debug96_table_triage.json').read_text(encoding='utf-8'))
counts=Counter(int(row['target_va'],16) for row in d['entries'])
for row in d['wrappers']:
    if row['first_instruction_shape']=='mov':
        print(hex(int(row['target_va'],16)),'count',counts[int(row['target_va'],16)],'instructions',row['instructions'],'tail',row['tail_jump_target_va'])
