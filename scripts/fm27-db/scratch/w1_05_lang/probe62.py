exec(open('scratch/w1_05_lang/probe46.py',encoding='utf-8').read().split("en=get(8,3)")[0])
import re
t25=get(8,25)
for pat in ('laliga','liga','primera'):
    out=[]
    for k,v in t25.items():
        if re.search(pat,v[0] or '',re.I):
            out.append((k,v[0]))
            if len(out)>=10: break
    print(pat,out)
