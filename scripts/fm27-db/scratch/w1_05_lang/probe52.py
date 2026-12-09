exec(open('scratch/w1_05_lang/probe46.py',encoding='utf-8').read().split("en=get(8,3)")[0])
en=get(8,3); zh=get(1000002,3); de=get(11,3)
for k in (2000104296,630,23502101,135535,2000093024,37087227):
    print(k,'EN',en[k][0],'B',en[k][10],'| ZH',zh[k][0] if k in zh else None,'| DE',de[k][0] if k in de else None)
# for B=1 rows, check zh name for 女 ratio and compare overall
b1=[k for k,v in en.items() if v[10]==1]
withwomen=sum(1 for k in b1 if k in zh and '女' in (zh[k][0] or ''))
print('B=1 rows',len(b1),'zh has 女:',withwomen)
b0=[k for k,v in en.items() if v[10]==0]
print('B=0 rows',len(b0),'zh has 女:',sum(1 for k in b0 if k in zh and '女' in (zh[k][0] or '')))
# B=1 rows where zh exists and has no 女: sample
n=0
for k in b1:
    if k in zh and '女' not in (zh[k][0] or ''):
        print('  B1 no-女',k,en[k][0],'|',zh[k][0]); n+=1
        if n>=10: break
