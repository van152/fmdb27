import sys
sys.path.insert(0,r"<fm27game>/scripts")
from t25_re_toolkit import PluginToolkit
tk=PluginToolkit()
def fns(cls,n=40):
    td,vts=tk.resolve_vtable(cls,n)
    return vts[0]["vfuncs"] if vts else []
a=fns(".?AVCLUB_FINANCE_BASE@db@@")
b=fns(".?AVWOMENS_FINANCE_BASE@db@@")
c=fns(".?AVCLUB_FINANCE@db@@")
print(len(a),len(b),len(c))
for i,(x,y) in enumerate(zip(a,b)):
    print(i, x, y, "SAME" if x==y else "DIFF", ("club_full="+c[i]) if i<len(c) else "")
tk.close()
