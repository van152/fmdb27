exec(open('scratch/w1_05_lang/probe46.py',encoding='utf-8').read().split("en=get(8,3)")[0])
import re
t25=get(8,25); t3=get(8,3)
def s(tbl,pat,lim=12):
    out=[]
    for k,v in tbl.items():
        if re.search(pat,v[0] or '',re.I):
            out.append((k,v[0]))
            if len(out)>=lim: break
    return out
print('t25 Spanish:', s(t25,'spanish|spain'))
print('t3 clubs w/ barcelona/madrid names:', s(t3,'barcelona|madrid|bayern|juventus|milan|arsenal|chelsea|tottenham|dortmund|psg|paris'))
