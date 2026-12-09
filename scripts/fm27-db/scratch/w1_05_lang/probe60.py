exec(open('scratch/w1_05_lang/probe46.py',encoding='utf-8').read().split("en=get(8,3)")[0])
import re
t3=get(8,3); t25=get(8,25); t21=get(8,21)
def s(tbl,pat,lim=8):
    out=[]
    for k,v in tbl.items():
        if re.search(pat,v[0] or '',re.I):
            out.append((k,v[0]))
            if len(out)>=lim: break
    return out
print('t25:', s(t25,'laliga|champions league|europa',12))
print('t21:', s(t21,'bernab|camp nou|allianz|old trafford|anfield|emirates'))
print('t3 madrid:', s(t3,r'^real madrid|^r\. madrid|atletico'))
print('t3 barca:', s(t3,'^fc barcelona|^barcelona$'))
