import sys, struct, runpy, collections, json
sys.path.insert(0,'<work-root>/fm24/tools/python'); sys.path.insert(0,'scripts')
d=json.load(open('scratch/t104/path.json'))
m=runpy.run_path('scripts/t38_multiframe.py', run_name='p')
codec=m['_codec'](); cache={}
raw=m['load_payload_mf'](codec,'server',24,cache)
H=14; T=13; ident=d['ident']; n=len(ident)
def body(i):
    s=H if i==0 else ident[i-1][0]+T
    return raw[s:ident[i][0]]
sel=[x[2] for x in ident]
for i in (56,60,89,50):
    b=body(i); c=struct.unpack_from('<H',b,33)[0]
    p=53+4*c
    print('row',i,'sel',sel[i],'len',len(b),'c',c,'p',p,'rest',len(b)-p, b[p:].hex())
