exec(open('scratch/w1_05_lang/probe13.py',encoding='utf-8').read().split('tot=0')[0])
from collections import Counter, defaultdict
for nm in ['lang_db.dat','lang_db_general.dat']:
    d,base,ents=load(nm); per=defaultdict(list)
    for e in ents:
        m=e['path'].rsplit('/',1)[1]
        tid='pn' if m.endswith('person_names.dat') else int(m.split('_')[1].split('.')[0])
        per[tid].append(e['size'])
    print('==',nm)
    for tid in sorted(per,key=str):
        sizes=per[tid]
        print('  tid',tid,'members',len(sizes),'nonzero',sum(1 for s in sizes if s>12),'total_bytes',sum(sizes))
