import sys, struct
sys.path.insert(0, r'<fm27game>/lib')
import live_mem as lm
p = lm.Proc.by_name('editor.exe')
for v in (20000721, 19981220, 20030629, 20030630):
    h = p.scan_int(v, 4, limit=40)
    print(v, len(h), [hex(x) for x in h[:20]])
