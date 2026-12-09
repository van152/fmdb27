exec(open('scratch/w1_05_lang/probe46.py',encoding='utf-8').read().split("en=get(8,3)")[0])
import re
n9=get(8,9); t3=get(8,3); t25=get(8,25); t21=get(8,21); t2=get(8,2); t0=get(8,0)
def show(tbl,name):
    out=[(k,v[0]) for k,v in tbl.items() if v[0]==name]
    print(' ',name,'->',out)
for n in ['England','Spain','China PR','Brazil','Argentina','Germany','France','Italy','Japan','South Korea','Netherlands','Portugal']:
    show(n9,n)
for n in ['Manchester United','Manchester City','Real Madrid','FC Barcelona','FC Bayern München','Liverpool','Arsenal','Chelsea','Juventus','Paris Saint-Germain','FC Internazionale Milano','AC Milan']:
    show(t3,n)
for n in ['Premier League','LaLiga','Bundesliga','UEFA Champions League','Italian Serie A','Ligue 1']:
    show(t25,n)
for n in ['Old Trafford','Santiago Bernabéu','Camp Nou','Anfield','Allianz Arena','Emirates Stadium']:
    show(t21,n)
for n in ['London','Manchester','Madrid','Barcelona','München','Beijing']:
    show(t2,n)
