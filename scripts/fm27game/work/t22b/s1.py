import sys, struct, time
sys.path.insert(0, r'<fm27game>/lib')
import live_mem as lm
p = lm.Proc.by_name('editor.exe')
t = time.time()
for s in ('Błaszczykowski', 'Premier League', 'Erling Braut Haaland', 'Erling Haaland'):
    b = s.encode('utf-8')
    h = p.scan(b, limit=12)
    print(s, len(h), [hex(x) for x in h[:8]])
print('scan time', time.time()-t)
