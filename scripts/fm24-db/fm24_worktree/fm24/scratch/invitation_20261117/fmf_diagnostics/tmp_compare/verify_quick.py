import json
P=r"<work-root>/fm24/reports/editor_fmf/tmp_compare"
def load(n): return json.load(open(P+"\\"+n,encoding="utf-8"))
def walk(x,path,out):
    if isinstance(x,dict):
        if x.get("field_code_raw")=="epyt":
            out.append((path,json.dumps(x["value"],ensure_ascii=False)[:160]))
        for k,v in x.items(): walk(v,path+[k],out)
    elif isinstance(x,list):
        for i,v in enumerate(x): walk(v,path+[i],out)
for name in ("世界0.3.6.json","世界0.3.6-修复.json"):
    d=load(name); out=[]; walk(d,[],out)
    print("==",name,"epyt count",len(out))
    for p,v in out[:20]: print(" ", [str(i) for i in p[-6:]], v)
