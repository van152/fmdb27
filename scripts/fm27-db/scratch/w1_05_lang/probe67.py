exec(open('scratch/w1_05_lang/probe46.py',encoding='utf-8').read().split("en=get(8,3)")[0])
for lid in (8,2,1000002,1000003):
    d_=get(lid,9)
    ks=list(d_)
    print('lid',lid,'rows',len(ks),'sorted',ks==sorted(ks))
    print('   first',[(k,d_[k][0],len(d_[k][6])) for k in ks[:5]])
