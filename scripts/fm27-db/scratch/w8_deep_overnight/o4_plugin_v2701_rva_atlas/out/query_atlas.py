import sqlite3,sys
from pathlib import Path
p=Path(__file__).with_name('v2701_plugin_atlas.sqlite')
c=sqlite3.connect(p)
q=' '.join(sys.argv[1:])
for r in c.execute('select hex(rva),text,subsystems from strings where text like ? limit 100',(f'%{q}%',)): print(*r,sep='\t')
