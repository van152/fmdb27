exec(open('scratch/w1_05_lang/probe46.py',encoding='utf-8').read().split("en=get(8,3)")[0])
n9=get(8,9); t3=get(8,3); t25=get(8,25); t21=get(8,21); t0=get(8,0); t2=get(8,2)
def find(tbl,pat,lim=6):
    import re
    return [(k,v[0]) for k,v in tbl.items() if re.search(pat,v[0] or '',re.I)][:lim]
print('NATIONS:', find(n9,'^(england|spain|china|brazil|argentina|germany|italy|france|japan|korea)'))
print('CLUBS:', find(t3,'^(manchester united|manchester city|real madrid|barcelona|bayern|juventus|liverpool|arsenal|chelsea|paris)'))
print('COMPS:', find(t25,'(premier league|^laliga|la liga|bundesliga|champions league|serie a|ligue 1)'))
print('STADIUMS:', find(t21,'(old trafford|santiago bernab|allianz arena|camp nou|anfield)'))
print('AWARDS:', find(t0,'(ballon|world footballer)'))
print('CITIES:', find(t2,'^(manchester|london|madrid|munich|barcelona)$'))
