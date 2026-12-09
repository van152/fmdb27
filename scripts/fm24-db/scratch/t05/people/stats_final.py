"""Final statistics pass -> stats.json (feeds attrs.json + verify.py)."""
import numpy as np, json, collections

c={k:np.load(f'cls{k}.npy') for k in (1,2,3,4,5)}
NULL4=0xFFFFFFFF

def col(a,o,w,signed=False):
    if w==1: return a[:,o].astype(np.int16 if signed else np.uint8)
    dt=f'<i{w}' if signed else f'<u{w}'
    return a[:,o:o+w].copy().view(dt).ravel().astype(np.int64)

def summarize(v,w):
    u=np.unique(v)
    d={'width':w,'uniq':int(len(u)),'min':int(v.min()),'max':int(v.max())}
    if w==4:
        d['null_ff']=int((v==NULL4).sum()); d['zero']=int((v==0).sum())
    elif w==2:
        d['zero']=int((v==0).sum()); d['null_ffff']=int((v==0xFFFF).sum())
    else:
        d['zero']=int((v==0).sum())
    return d

FIELDS_123=[(2,4),(6,4),(10,4),(14,4),(18,4),(22,4),(26,4),(30,4),(34,4),(38,4),
            (42,2),(44,2),(46,2),(48,2),(50,2),(52,2),(54,2),(56,2),(58,2),
            (60,1),(61,1),(62,1),(63,4),(67,4),(71,4),(75,4),(79,4)]
SIGNED={42,44,46,48,50}
out={'classes':{},'tests':{},'prefix8':{}}
for k in (1,2,3):
    a=c[k]; rows={}
    for o,w in FIELDS_123:
        rows[f'{o}:{w}']=summarize(col(a,o,w,o in SIGNED),w)
    out['classes'][str(k)]={'n':int(len(a)),'fields':rows}

a2=c[2]
# --- targeted tests ---------------------------------------------------------
v34=col(a2,34,4); v38=col(a2,38,4); v10=col(a2,10,4)
out['tests']['ro38_null_vs_cti_null']={
 'ro38_null':int((v38==NULL4).sum()),'cti_null':int((v10==NULL4).sum()),
 'both_null':int(((v38==NULL4)&(v10==NULL4)).sum()),
 'ro38_null_and_cti_set':int(((v38==NULL4)&(v10!=NULL4)).sum()),
 'ro38_set_and_cti_null':int(((v38!=NULL4)&(v10==NULL4)).sum())}
# ro34 vs ability / age
ca=col(a2,48,2); age=col(a2,62,1)
out['tests']['ro34_by_ca_band']={}
for lo,hi in ((0,0),(1,99),(100,129),(130,159),(160,200)):
    m=(ca>=lo)&(ca<=hi)
    if m.sum(): out['tests']['ro34_by_ca_band'][f'{lo}-{hi}']={'n':int(m.sum()),'mean':int(v34[m].mean()),'median':int(np.median(v34[m]))}
out['tests']['ro34_by_age_band']={}
for lo,hi in ((0,0),(1,17),(18,23),(24,29),(30,34),(35,49)):
    m=(age>=lo)&(age<=hi)
    if m.sum(): out['tests']['ro34_by_age_band'][f'{lo}-{hi}']={'n':int(m.sum()),'mean':int(v34[m].mean())}
out['tests']['ro34_div']={f'div{d}':round(float((v34%d==0).mean()),4) for d in (1,5,25,100,1000,10000,2500)}
# 8B prefix distinct values
for k in (1,2,3,4,5):
    a=c[k]
    p8=a[:,63:71] if k in (1,2,3) else (a[:,14:22] if k==4 else a[:,2:10])
    flat=p8.view('<u8').ravel() if p8.shape[1]==8 else None
    if flat is None: continue
    u,n=np.unique(flat,return_counts=True)
    out['prefix8'][str(k)]={'uniq':int(len(u)),'zero':int((flat==0).sum()),'n':int(len(flat)),
        'top':[[int(x),int(y)] for x,y in zip(u[np.argsort(n)[::-1][:6]],n[np.argsort(n)[::-1][:6]])]}
# high-dword determinism for the four 8B pairs
det={}
for lo,hi,label in ((2,6,'Pnti'),(10,14,'Pcti'),(18,22,'Pnai'),(26,30,'obj0x38')):
    A=col(a2 if False else c[2],lo,4); B=col(c[2],hi,4)
    m=(A!=NULL4)&(B!=NULL4)
    p={}
    for x,y in zip(A[m],B[m]): p.setdefault(int(x),set()).add(int(y))
    det[label]={'pairs':int(m.sum()),'distinct_low':len(p),'low_with_multi_high':sum(1 for s in p.values() if len(s)>1),
                'low_eq_high':int((A[m]==B[m]).sum())}
out['tests']['pair_determinism']=det
# class4 / class5
a4=c[4]; a5=c[5]
out['classes']['4']={'n':int(len(a4)),'fields':{f'{o}:{w}':summarize(col(a4,o,w),w)
     for o,w in ((1,1),(2,4),(6,4),(10,2),(12,2),(14,4),(18,4),(22,4),(26,4),(30,4))}}
out['classes']['5']={'n':int(len(a5)),'fields':{f'{o}:{w}':summarize(col(a5,o,w),w)
     for o,w in ((1,1),(2,4),(6,4),(10,4),(14,4),(18,4))}}
json.dump(out,open('stats.json','w'),indent=1)
for k in ('1','2','3'):
    print(f"### class {k} n={out['classes'][k]['n']}")
    for key,v in out['classes'][k]['fields'].items():
        print(f"   {key:>7} uniq={v['uniq']:>7} min={v['min']:>12} max={v['max']:>12} "
              f"zero={v.get('zero',0):>7} nullFF={v.get('null_ff',0):>7}")
print('### tests'); print(json.dumps(out['tests'],indent=1)[:2600])
print('### prefix8'); print(json.dumps(out['prefix8'],indent=1))
print('### class4'); print(json.dumps(out['classes']['4']['fields'],indent=1))
print('### class5'); print(json.dumps(out['classes']['5']['fields'],indent=1))
