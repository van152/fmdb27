exec(open('scratch/w1_05_lang/probe46.py',encoding='utf-8').read().split("en=get(8,3)")[0])
import re
t3=get(8,3); t25=get(8,25); t21=get(8,21); t9=get(8,9)
def s(tbl,pat,lim=8):
    return [(k,v[0]) for k,v in tbl.items() if re.search(pat,v[0] or '',re.I)][:lim]
print('t3 real/barca:', s(t3,'real madrid|barcelona|bayern|manchester|liverpool'))
print('t25 la liga/ucl:', s(t25,'laliga|la liga|champions league|euro','20'))
print('t21 stadiums:', s(t21,'bernab|camp nou|allianz|old trafford|anfield'))
print('t9 nations:', [(k,v[0]) for k,v in t9.items() if v[0] in ('England','Spain','China PR','Brazil','Argentina')])
